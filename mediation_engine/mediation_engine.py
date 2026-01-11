import csv
import os
import json
import logging
import time
import random
from datetime import datetime
from collections import deque
from kafka import KafkaConsumer, KafkaProducer

# --- Configuration from Environment Variables ---
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
KAFKA_BROKERS = os.getenv('KAFKA_BROKERS', 'localhost:9092').split(',')
RAW_TOPIC = os.getenv('KAFKA_RAW_TOPIC', 'raw_usage_data')
CLEAN_TOPIC = os.getenv('KAFKA_CLEAN_TOPIC', 'clean_usage_data')
DEFECTUOUS_TOPIC = os.getenv('KAFKA_DEFECTUOUS_TOPIC', 'defectuous_data')
DATA_DIR = os.getenv('DATA_DIR', '/app/data')
# ISSUE #8 FIX: Configurable deduplication window size (default 100,000)
DEDUP_WINDOW_SIZE = int(os.getenv('DEDUP_WINDOW_SIZE', '100000'))
# ISSUE #7 FIX: Configurable batch size for CSV writes
BATCH_SIZE = int(os.getenv('BATCH_SIZE', '100'))

# --- ISSUE #4 FIX: Create data directory BEFORE setting up logging ---
os.makedirs(DATA_DIR, exist_ok=True)

# --- Logging Configuration ---
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(DATA_DIR, 'mediation.log'))
    ]
)
logger = logging.getLogger(__name__)

CSV_DEFECT_FILE = os.path.join(DATA_DIR, "defectuous_records.csv")
CSV_DEFECT_HEADERS = ["record", "errors"]

CSV_CLEAN_FILE = os.path.join(DATA_DIR, "normalized_records.csv")
CSV_CLEAN_HEADERS = [
    "record_id", "record_type", "timestamp", "cell_id", "technology",
    "caller_id", "callee_id", "duration_sec",
    "sender_id", "receiver_id",
    "user_id", "data_volume_mb", "session_duration_sec"
]

# Création fichiers CSV s'ils n'existent pas
def create_csv_if_not_exists(filename, headers):
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    if not os.path.exists(filename):
        logger.info(f"Création fichier CSV : {filename}")
        with open(filename, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()

create_csv_if_not_exists(CSV_DEFECT_FILE, CSV_DEFECT_HEADERS)
create_csv_if_not_exists(CSV_CLEAN_FILE, CSV_CLEAN_HEADERS)

# --- Kafka Connection with Retry ---
def create_kafka_consumer(max_retries=10, retry_delay=5):
    for attempt in range(max_retries):
        try:
            consumer = KafkaConsumer(
                RAW_TOPIC,
                bootstrap_servers=KAFKA_BROKERS,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset='latest',
                enable_auto_commit=True,
                group_id='mediation-engine'
            )
            logger.info(f"✅ Connecté à Kafka (consumer): {KAFKA_BROKERS}")
            return consumer
        except Exception as e:
            logger.warning(f"⚠️ Tentative {attempt + 1}/{max_retries} - Erreur Kafka: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
    raise Exception("❌ Impossible de se connecter à Kafka")

def create_kafka_producer(max_retries=10, retry_delay=5):
    for attempt in range(max_retries):
        try:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BROKERS,
                value_serializer=lambda m: json.dumps(m).encode('utf-8')
            )
            logger.info(f"✅ Connecté à Kafka (producer): {KAFKA_BROKERS}")
            return producer
        except Exception as e:
            logger.warning(f"⚠️ Tentative {attempt + 1}/{max_retries} - Erreur Kafka: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
    raise Exception("❌ Impossible de se connecter à Kafka")

consumer = create_kafka_consumer()
producer = create_kafka_producer()

# ISSUE #8 FIX: Increased deduplication window (configurable, default 100,000)
SEEN_IDS = deque(maxlen=DEDUP_WINDOW_SIZE)

VALID_RECORD_TYPES = {"voice", "sms", "data"}
VALID_TECHNOLOGIES = {"2G", "3G", "4G", "5G", "LTE"}

def validate_and_normalize(r):
    errors = []

    # Vérifier record_type
    rt = r.get("record_type")
    if rt not in VALID_RECORD_TYPES:
        errors.append("R1: record_type invalide ou manquant")

    # Vérifier timestamp au format ISO 8601 avec timezone
    ts = r.get("timestamp")
    if not ts:
        errors.append("R2: timestamp manquant ou vide")
    else:
        try:
            # Essaie de parser la date ISO (ex: 2025-06-11T12:34:56.789+00:00)
            datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except Exception:
            errors.append("R2: timestamp au format invalide")

    # Vérifier technology si présent
    tech = r.get("technology")
    if tech and tech not in VALID_TECHNOLOGIES:
        errors.append("R4: technology invalide")

    if rt == "voice":
        if not r.get("caller_id") or not r.get("callee_id"):
            errors.append("R3_voice: caller_id ou callee_id manquant")
        if not isinstance(r.get("duration_sec"), (int, float)) or r["duration_sec"] < 0:
            errors.append("R3_voice: duration_sec invalide")
    elif rt == "sms":
        if not r.get("sender_id") or not r.get("receiver_id"):
            errors.append("R3_sms: sender_id ou receiver_id manquant")
    elif rt == "data":
        if not r.get("user_id"):
            errors.append("R3_data: user_id manquant")
        if not isinstance(r.get("data_volume_mb"), (int, float)) or r["data_volume_mb"] < 0:
            errors.append("R3_data: data_volume_mb invalide")

    if not errors:
        clean = {
            "record_type": rt,
            "timestamp": ts,
            "cell_id": r.get("cell_id"),
            "technology": tech
        }
        if rt == "voice":
            clean.update({
                "caller_id": r["caller_id"],
                "callee_id": r["callee_id"],
                "duration_sec": r["duration_sec"]
            })
        elif rt == "sms":
            clean.update({
                "sender_id": r["sender_id"],
                "receiver_id": r["receiver_id"]
            })
        else:  # data
            clean.update({
                "user_id": r["user_id"],
                "data_volume_mb": r["data_volume_mb"],
                "session_duration_sec": r.get("session_duration_sec")
            })
        return clean, None
    else:
        return None, errors

print("🚀 Médiation Kafka démarrée...")
logging.info("Médiation Kafka démarrée...")

# ISSUE #7 FIX: Batch processing for efficient CSV writes
clean_batch = []
defect_batch = []

def flush_clean_batch():
    """Write accumulated clean records to CSV in batch"""
    global clean_batch
    if not clean_batch:
        return
    try:
        with open(CSV_CLEAN_FILE, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=CSV_CLEAN_HEADERS)
            for row in clean_batch:
                writer.writerow(row)
        logger.info(f"✅ Batch écrit dans CSV normalisés: {len(clean_batch)} records")
        clean_batch = []
    except Exception as e:
        logger.error(f"❌ Erreur écriture batch CSV normalisés: {e}")

def flush_defect_batch():
    """Write accumulated defect records to CSV in batch"""
    global defect_batch
    if not defect_batch:
        return
    try:
        with open(CSV_DEFECT_FILE, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=CSV_DEFECT_HEADERS)
            for row in defect_batch:
                writer.writerow(row)
        logger.info(f"✅ Batch écrit dans CSV défectueux: {len(defect_batch)} records")
        defect_batch = []
    except Exception as e:
        logger.error(f"❌ Erreur écriture batch CSV défectueux: {e}")

while True:
    try:
        for msg in consumer:
            raw = msg.value
            record_id = raw.get("record_id")
            if not record_id:
                record_id = f"{raw.get('record_type', 'unknown')}_{raw.get('timestamp', time.time())}_{random.randint(1000, 9999)}"
                raw["record_id"] = record_id

            if record_id in SEEN_IDS:
                logger.warning(f"⚠️ Doublon ignoré : {record_id}")
                continue
            else:
                SEEN_IDS.append(record_id)

            logging.info(f"⏳ Traitement record_id: {record_id}")
            clean, errs = validate_and_normalize(raw)

            if clean:
                try:
                    producer.send(CLEAN_TOPIC, clean)
                    logging.info(f"✅ Envoyé dans {CLEAN_TOPIC}: {clean}")
                except Exception as e:
                    logging.error(f"Erreur d'envoi Kafka dans {CLEAN_TOPIC}: {e}")

                # ISSUE #7 FIX: Batch CSV writes for better performance
                clean_for_csv = dict(clean)
                clean_for_csv["record_id"] = record_id
                row = {k: clean_for_csv.get(k) for k in CSV_CLEAN_HEADERS}
                clean_batch.append(row)
                
                if len(clean_batch) >= BATCH_SIZE:
                    flush_clean_batch()

            else:
                defect = {
                    "original": raw,
                    "errors": errs
                }
                try:
                    producer.send(DEFECTUOUS_TOPIC, defect)
                    logging.warning(f"❌ Défaut dans {DEFECTUOUS_TOPIC}: {defect}")
                except Exception as e:
                    logging.error(f"Erreur d'envoi Kafka dans {DEFECTUOUS_TOPIC}: {e}")

                # ISSUE #7 FIX: Batch CSV writes for better performance
                defect_batch.append({
                    "record": json.dumps(raw),
                    "errors": "; ".join(errs) if errs else ""
                })
                
                if len(defect_batch) >= BATCH_SIZE:
                    flush_defect_batch()

        # Flush remaining records at end of consumer poll
        flush_clean_batch()
        flush_defect_batch()

    except Exception as e:
        print(f"❌ Erreur boucle Kafka: {e}")
        logging.error(f"Erreur dans la boucle principale Kafka: {e}")
        # Flush batches on error
        flush_clean_batch()
        flush_defect_batch()
        time.sleep(5)

