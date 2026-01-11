import json
import time
import random
import os
import logging
from datetime import datetime, timezone, timedelta
from kafka import KafkaProducer
from faker import Faker
import psycopg2

# --- Logging Configuration ---
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# --- Configuration from Environment Variables ---
KAFKA_BROKERS = os.getenv('KAFKA_BROKERS', 'localhost:9092')
KAFKA_TOPIC = os.getenv('KAFKA_TOPIC', 'raw_usage_data')
EVENTS_PER_SECOND = int(os.getenv('EVENTS_PER_SECOND', 1))
ERROR_RATIO = float(os.getenv('ERROR_RATIO', 0.05))
DIST_VOICE = float(os.getenv('DISTRIBUTION_VOICE', 0.6))
DIST_SMS = float(os.getenv('DISTRIBUTION_SMS', 0.1))
DIST_DATA = float(os.getenv('DISTRIBUTION_DATA', 0.3))

# PostgreSQL Configuration
POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'localhost')
POSTGRES_PORT = os.getenv('POSTGRES_PORT', '5432')
POSTGRES_DB = os.getenv('POSTGRES_DB', 'telecom_db')
POSTGRES_USER = os.getenv('POSTGRES_USER', 'admin')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD', 'admin123')

if not (0.99 < (DIST_VOICE + DIST_SMS + DIST_DATA) < 1.01):
    logger.warning("⚠️ La somme des distributions n'est pas égale à 1.")

fake = Faker('fr_FR')

# --- Charger les clients depuis PostgreSQL ---
def load_registered_numbers():
    max_retries = 5
    retry_delay = 5
    
    for attempt in range(max_retries):
        try:
            conn = psycopg2.connect(
                dbname=POSTGRES_DB,
                user=POSTGRES_USER,
                password=POSTGRES_PASSWORD,
                host=POSTGRES_HOST,
                port=POSTGRES_PORT
            )
            cur = conn.cursor()
            # ISSUE #5 FIX: Load msisdn directly from database instead of constructing from customer_id
            cur.execute("SELECT msisdn FROM customers WHERE status = 'active'")
            rows = cur.fetchall()
            numbers = [r[0] for r in rows if r[0]]  # Use msisdn directly
            cur.close()
            conn.close()
            return numbers
        except Exception as e:
            logger.warning(f"⚠️ Tentative {attempt + 1}/{max_retries} - Erreur PostgreSQL: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
    
    logger.error("❌ Impossible de se connecter à PostgreSQL après plusieurs tentatives")
    return []

registered_numbers = load_registered_numbers()
logger.info(f"📦 {len(registered_numbers)} numéros chargés depuis PostgreSQL.")

# --- Utilitaires ---
def get_timestamp_iso():
    return datetime.now(timezone.utc).isoformat()

def generate_record_id(record_type):
    return f"{record_type}_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"

def generate_phone_number():
    if registered_numbers:
        return random.choice(registered_numbers)
    return f"2126{random.randint(10000000, 99999999)}"

def generate_cell_id():
    cities = ["ALHOCEIMA", "IMZOUREN", "CASABLANCA", "RABAT", "TANGER"]
    return f"{random.choice(cities)}_{random.randint(1, 50)}"

def generate_technology():
    return random.choice(["2G", "3G", "4G", "5G"])

# --- Générateurs CDR/EDR ---
def generate_voice_cdr(timestamp):
    tech = generate_technology()
    duration = random.randint(5, 600 if tech == "2G" else 3600)
    return {
        "record_type": "voice",
        "timestamp": timestamp,
        "caller_id": generate_phone_number(),
        "callee_id": generate_phone_number(),
        "duration_sec": duration,
        "cell_id": generate_cell_id(),
        "technology": tech
    }

def generate_sms_cdr(timestamp):
    return {
        "record_type": "sms",
        "timestamp": timestamp,
        "sender_id": generate_phone_number(),
        "receiver_id": generate_phone_number(),
        "cell_id": generate_cell_id(),
        "technology": generate_technology()
    }

def generate_data_edr(timestamp):
    tech = generate_technology()
    if tech == "2G":
        data_volume = round(random.uniform(0.01, 5.0), 2)
    elif tech in ["4G", "5G", "LTE"]:
        data_volume = round(random.uniform(10.0, 2048.0), 2)
    else:
        data_volume = round(random.uniform(0.1, 1024.0), 2)
    return {
        "record_type": "data",
        "timestamp": timestamp,
        "user_id": generate_phone_number(),
        "data_volume_mb": data_volume,
        "session_duration_sec": random.randint(30, 7200),
        "cell_id": generate_cell_id(),
        "technology": tech
    }

# --- Anomalies ---
def introduce_anomalies(record):
    if random.random() < ERROR_RATIO:
        anomaly = random.choice([
            "missing_field", "corrupted_data_numeric",
            "corrupted_data_non_numeric_phone", "unsupported_service_type",
            "out_of_order_timestamp_soon"
        ])
        print(f"⚠️ Anomalie injectée: {anomaly} ({record.get('record_type', 'N/A')})")

        if anomaly == "missing_field" and record["record_type"] == "voice":
            record.pop("callee_id", None)
        elif anomaly == "missing_field" and record["record_type"] == "data":
            record.pop("data_volume_mb", None)
        elif anomaly == "corrupted_data_numeric" and "duration_sec" in record:
            record["duration_sec"] = -abs(record["duration_sec"])
        elif anomaly == "corrupted_data_numeric" and "data_volume_mb" in record:
            record["data_volume_mb"] = -abs(record["data_volume_mb"])
        elif anomaly == "corrupted_data_non_numeric_phone" and "caller_id" in record:
            record["caller_id"] = "INVALID_NUMBER"
        elif anomaly == "unsupported_service_type":
            record["record_type"] = "fax"
        elif anomaly == "out_of_order_timestamp_soon":
            try:
                ts = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
                record["timestamp"] = (ts + timedelta(seconds=random.randint(-300, 300))).isoformat()
            except:
                pass
    return record

# --- Kafka Producer ---
try:
    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKERS,
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )
    print(f"✅ Connecté à Kafka: {KAFKA_BROKERS}")
except Exception as e:
    print(f"❌ Erreur Kafka: {e}")
    exit(1)

# --- Boucle principale ---
print(f"🚀 Génération vers topic Kafka: {KAFKA_TOPIC}")
print(f"🎯 Config: Events/sec={EVENTS_PER_SECOND}, ErrorRatio={ERROR_RATIO}")
print(f"📊 Répartition: Voice={DIST_VOICE}, SMS={DIST_SMS}, Data={DIST_DATA}")

counter = 0
try:
    while True:
        ts = get_timestamp_iso()
        rand = random.random()

        if rand < DIST_VOICE:
            record = generate_voice_cdr(ts)
        elif rand < DIST_VOICE + DIST_SMS:
            record = generate_sms_cdr(ts)
        else:
            record = generate_data_edr(ts)

        record = introduce_anomalies(record)

        # Ajouter un identifiant unique
        record["record_id"] = generate_record_id(record["record_type"])

        producer.send(KAFKA_TOPIC, record)
        counter += 1

        if random.random() < 0.01:  # 1% de doublons simulés
            producer.send(KAFKA_TOPIC, record)
            counter += 1
            print("📤 Doublon simulé.")

        if counter % 10 == 0:
            producer.flush()
            print(f"📦 {counter} messages envoyés. Dernier: {record.get('record_type')}")

        time.sleep(1.0 / EVENTS_PER_SECOND)

except KeyboardInterrupt:
    print("🛑 Arrêt manuel.")
finally:
    if producer:
        producer.flush()
        producer.close()
        print("✅ Producteur Kafka fermé.")
