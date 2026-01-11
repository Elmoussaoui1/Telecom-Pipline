import os
import logging
from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.window import Window

# === Logging Configuration ===
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# === Configuration from Environment Variables ===
POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'postgres')
POSTGRES_PORT = os.getenv('POSTGRES_PORT', '5432')
POSTGRES_DB = os.getenv('POSTGRES_DB', 'telecom_db')
POSTGRES_USER = os.getenv('POSTGRES_USER', 'admin')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD', 'admin123')
SPARK_MASTER = os.getenv('SPARK_MASTER_URL', 'spark://spark-master:7077')
JDBC_JAR_PATH = os.getenv('JDBC_JAR_PATH', '/home/spark/jars/postgresql-42.2.27.jar')

VAT_RATE = float(os.getenv('VAT_RATE', '0.20'))
REGULATORY_FEE = float(os.getenv('REGULATORY_FEE', '1.0'))
INVOICE_PREFIX = os.getenv('INVOICE_PREFIX', 'INV')
PAYMENT_TERMS_DAYS = int(os.getenv('PAYMENT_TERMS_DAYS', '30'))

logger.info(f"🚀 Starting Billing Engine with Spark Master: {SPARK_MASTER}")

spark = SparkSession.builder \
    .appName("TelecomBillingEngine") \
    .master(SPARK_MASTER) \
    .config("spark.jars", JDBC_JAR_PATH) \
    .getOrCreate()

pg_url = f"jdbc:postgresql://{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
pg_config = {
    "url": pg_url,
    "properties": {
        "user": POSTGRES_USER,
        "password": POSTGRES_PASSWORD,
        "driver": "org.postgresql.Driver"
    }
}

logger.info(f"📊 Connecting to PostgreSQL: {pg_url}")

def get_billing_period(date_col, activation_date):
    return date_format(
        add_months(activation_date, 
                   floor(months_between(date_col, activation_date))),
        "yyyy-MM-dd"
    )

rated_usage = spark.read.jdbc(
    pg_config["url"],
    "(SELECT * FROM rated_usage WHERE rating_status = 'rated') as rated",
    properties=pg_config["properties"]
)

customers = spark.read.jdbc(
    pg_config["url"],
    "customers",
    properties=pg_config["properties"]
).filter(col("status") == "active") 

rate_plans = spark.read.jdbc(
    pg_config["url"],
    "product_rates",
    properties=pg_config["properties"]
)

discounts = spark.read.jdbc(
    pg_config["url"],
    "discounts",
    properties=pg_config["properties"]
).filter(col("is_active") == True)

# === Join rated_usage with customers to get customer info ===
billing_base = rated_usage.join(
    customers.select("customer_id", "msisdn", "rate_plan_id", "customer_type", 
                    "loyalty_months", "activation_date", "name", "email"),
    "customer_id"
)

# === Join with rate_plans to get pricing info ===
billing_with_plans = billing_base.join(
    rate_plans.alias("rp"),
    (billing_base["rate_plan_id"] == col("rp.rate_plan_id")) & 
    (billing_base["record_type"] == col("rp.service_type")),
    "left"
).select(
    billing_base["*"],
    col("rp.unit_price"),
    col("rp.free_units")
)

# === Calculate billing period based on activation date ===
billing_with_period = billing_with_plans.withColumn(
    "billing_period",
    get_billing_period(col("timestamp"), col("activation_date"))
)

# === ISSUE #1 FIX: Include rate_plan_id, customer_type, name, email in groupBy ===
usage_agg = billing_with_period.groupBy(
    "customer_id", "billing_period", "record_type", 
    "rate_plan_id", "customer_type", "name", "email"
).agg(
    sum("charged_amount").alias("amount"),
    sum(when(col("record_type") == "voice", col("duration_sec")).otherwise(0)).alias("voice_sec"),
    sum(when(col("record_type") == "data", col("data_volume_mb")).otherwise(0)).alias("data_mb"),
    count("*").alias("events"),
    first("unit_price").alias("unit_price"),
    first("free_units").alias("free_units")
)

# === Apply free units and calculate final charged amount ===
free_units_applied = usage_agg.withColumn(
    "charged_amount",
    when(col("record_type") == "voice",
         greatest(col("voice_sec") - coalesce(col("free_units"), lit(0)), lit(0)) * coalesce(col("unit_price"), lit(0)))
    .when(col("record_type") == "data",
         greatest(col("data_mb") - coalesce(col("free_units"), lit(0)), lit(0)) * coalesce(col("unit_price"), lit(0)))
    .otherwise(col("amount"))
)

# === Apply discounts based on customer_type ===
discounts_applied = free_units_applied.join(
    discounts.alias("d"),
    col("customer_type") == col("d.customer_type"),
    "left"
).withColumn(
    "discount",
    when(col("discount_type") == "percentage", 
         col("charged_amount") * coalesce(col("discount_value"), lit(0)) / 100)
    .otherwise(coalesce(col("discount_value"), lit(0)))
)

# === ISSUE #2 FIX: Carry name and email through the aggregation ===
usage_with_discounts = discounts_applied.groupBy(
    "customer_id", "billing_period", "record_type", "name", "email"
).agg(
    sum("charged_amount").alias("subtotal"),
    sum("discount").alias("total_discount"),
    first("voice_sec").alias("voice_sec"),
    first("data_mb").alias("data_mb"),
    first("events").alias("events")
)

# === Generate invoices with proper column references ===
invoices = usage_with_discounts.groupBy("customer_id", "billing_period").agg(
    first("name").alias("customer_name"),
    first("email").alias("email"),
    sum("subtotal").alias("subtotal"),
    sum(coalesce(col("total_discount"), lit(0))).alias("total_discount"),
    (sum("subtotal") - sum(coalesce(col("total_discount"), lit(0)))).alias("net_amount"),
    ((sum("subtotal") - sum(coalesce(col("total_discount"), lit(0)))) * VAT_RATE).alias("vat_amount"),
    lit(REGULATORY_FEE).alias("regulatory_fee"),
    collect_list(struct(
        col("record_type"),
        col("voice_sec"),
        col("data_mb"),
        col("events"),
        col("subtotal"),
        col("total_discount")
    )).alias("services")
).withColumn(
    "invoice_number",
    concat(lit(INVOICE_PREFIX), lit("-"), col("customer_id"), lit("-"), 
           regexp_replace(col("billing_period"), "-", ""))
).withColumn(
    "invoice_date", current_date()
).withColumn(
    "due_date", date_add(col("invoice_date"), PAYMENT_TERMS_DAYS)
)

try:
    invoice_count = invoices.count()
    invoices.write.jdbc(
        url=pg_config["url"],
        table="invoices",
        mode="append",
        properties=pg_config["properties"]
    )
    logger.info(f"✅ Billing terminé avec succès. {invoice_count} invoices written to database.")
except Exception as e:
    logger.error(f"❌ Failed to write invoices to database: {e}")
    raise
finally:
    spark.stop()