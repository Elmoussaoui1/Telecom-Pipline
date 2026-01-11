import os
import logging
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, lit, when, current_timestamp, coalesce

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
INPUT_CSV = os.getenv('INPUT_CSV', '/app/data/normalized_records.csv')
JDBC_JAR_PATH = os.getenv('JDBC_JAR_PATH', '/home/spark/jars/postgresql-42.2.27.jar')
DEFAULT_RATE_PLAN_ID = int(os.getenv('DEFAULT_RATE_PLAN_ID', '1'))

# === Configuration SparkSession ===
logger.info(f"🚀 Starting Rating Engine with Spark Master: {SPARK_MASTER}")
spark = SparkSession.builder \
    .appName("RatingEngine") \
    .master(SPARK_MASTER) \
    .config("spark.jars", JDBC_JAR_PATH) \
    .getOrCreate()

# === PostgreSQL Connection ===
pg_url = f"jdbc:postgresql://{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
pg_properties = {
    "user": POSTGRES_USER,
    "password": POSTGRES_PASSWORD,
    "driver": "org.postgresql.Driver"
}

logger.info(f"📊 Connecting to PostgreSQL: {pg_url}")

# === ISSUE #6 FIX: Load all product_rates for the default rate plan (not just first 3) ===
try:
    rates_df = spark.read.jdbc(
        pg_url,
        f"(SELECT * FROM product_rates WHERE rate_plan_id = {DEFAULT_RATE_PLAN_ID}) as pr",
        properties=pg_properties
    )
    logger.info("✅ Product rates loaded successfully")
except Exception as e:
    logger.error(f"❌ Failed to load product rates: {e}")
    spark.stop()
    raise

# === Convertir en dictionnaire pour accès rapide ===
rates = {row["service_type"]: {"unit_price": row["unit_price"], "free_units": row["free_units"]}
         for row in rates_df.collect()}
logger.info(f"📋 Rates loaded: {rates}")

# === Validate that all required service types are present ===
required_services = {"voice", "sms", "data"}
missing_services = required_services - set(rates.keys())
if missing_services:
    logger.error(f"❌ Missing rate configuration for services: {missing_services}")
    spark.stop()
    raise ValueError(f"Missing rate configuration for services: {missing_services}")

# === ISSUE #3 FIX: Load customers table to map phone numbers to customer_id ===
try:
    customers_df = spark.read.jdbc(
        pg_url,
        "(SELECT customer_id, msisdn FROM customers WHERE status = 'active') as c",
        properties=pg_properties
    )
    logger.info(f"✅ Loaded {customers_df.count()} customers for lookup")
except Exception as e:
    logger.error(f"❌ Failed to load customers: {e}")
    spark.stop()
    raise

# === Charger le fichier normalisé généré par la médiation ===
logger.info(f"📂 Loading normalized records from: {INPUT_CSV}")
try:
    df = spark.read.option("header", True).option("inferSchema", True).csv(INPUT_CSV)
    record_count = df.count()
    logger.info(f"✅ Loaded {record_count} records from CSV")
except Exception as e:
    logger.error(f"❌ Failed to load CSV: {e}")
    spark.stop()
    raise

# === Create a unified phone number column based on record type ===
df = df.withColumn(
    "phone_number",
    when(col("record_type") == "voice", col("caller_id"))
    .when(col("record_type") == "sms", col("sender_id"))
    .when(col("record_type") == "data", col("user_id"))
    .otherwise(None)
)

# === ISSUE #3 FIX: Join with customers to get customer_id ===
df_with_customer = df.join(
    customers_df,
    df["phone_number"] == customers_df["msisdn"],
    "left"
).drop("msisdn", "phone_number")

# === Calculer charged_amount selon record_type ===
df_rated = df_with_customer.withColumn(
    "charged_amount",
    when(col("record_type") == "voice",
         coalesce(col("duration_sec"), lit(0)) * lit(rates["voice"]["unit_price"]))
    .when(col("record_type") == "sms",
          lit(rates["sms"]["unit_price"]))
    .when(col("record_type") == "data",
          when(coalesce(col("data_volume_mb"), lit(0)) <= lit(rates["data"]["free_units"]),
               lit(0.0))
          .otherwise((coalesce(col("data_volume_mb"), lit(0)) - lit(rates["data"]["free_units"])) * lit(rates["data"]["unit_price"])))
    .otherwise(0.0)
)

# === Sélectionner les colonnes finales pour insertion ===
df_final = df_rated.select(
    col("record_id"),
    col("customer_id"),
    col("record_type"),
    col("timestamp"),
    col("caller_id"),
    col("callee_id"),
    col("sender_id"),
    col("receiver_id"),
    col("user_id"),
    col("data_volume_mb"),
    col("duration_sec"),
    col("charged_amount"),
    current_timestamp().alias("rating_time"),
    lit("rated").alias("rating_status")
)

# === Écrire dans la table rated_usage ===
try:
    df_final.write.jdbc(
        url=pg_url,
        table="rated_usage",
        mode="append",
        properties=pg_properties
    )
    logger.info(f"✅ Rating terminé avec succès. {record_count} records written to database.")
except Exception as e:
    logger.error(f"❌ Failed to write to database: {e}")
    raise
finally:
    spark.stop()
