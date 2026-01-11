# 📞 Telecom Billing Pipeline

A complete Big Data pipeline for processing telecom usage records (CDR/EDR), rating them according to tariff plans, and generating customer invoices.

![Pipeline Status](https://img.shields.io/badge/status-development-yellow)
![Python](https://img.shields.io/badge/python-3.11-blue)
![Spark](https://img.shields.io/badge/spark-3.1-orange)
![Kafka](https://img.shields.io/badge/kafka-7.5.0-red)
![PostgreSQL](https://img.shields.io/badge/postgresql-14-blue)

---

##  Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Components](#components)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Usage](#usage)
- [Database Schema](#database-schema)
- [Testing](#testing)

---

##  Overview

This project simulates a complete **Telecom Billing System** that processes usage data through four main stages:

```
┌──────────────┐    ┌─────────────┐    ┌────────────┐    ┌─────────────┐
│   Generator  │───▶│  Mediation  │───▶│   Rating   │───▶│   Billing   │
│    (CDR)     │    │   Engine    │    │   Engine   │    │   Engine    │
└──────────────┘    └─────────────┘    └────────────┘    └─────────────┘
       │                  │                  │                  │
       ▼                  ▼                  ▼                  ▼
    Kafka            Kafka/CSV          PostgreSQL        PostgreSQL
```

### Key Features

-  **Real-time streaming** with Apache Kafka
-  **Scalable processing** with Apache Spark
-  **Persistent storage** with PostgreSQL
-  **Containerized** deployment with Docker
-  **Data quality** validation and error handling
-  **Flexible rating** with multiple tariff plans
-  **Invoice generation** with VAT and discounts

---

##  Architecture

### System Architecture

```
                                    TELECOM BILLING PIPELINE
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                                                                         │
    │  ┌─────────────┐         ┌──────────────────────────────────────────┐  │
    │  │   Kafka     │         │           Apache Spark Cluster           │  │
    │  │  (KRaft)    │         │  ┌─────────────┐    ┌─────────────────┐  │  │
    │  │             │         │  │   Master    │    │    Workers      │  │  │
    │  │ Topics:     │         │  │   :7077     │    │   :8081-8085    │  │  │
    │  │ • raw_data  │◀────────┤  └─────────────┘    └─────────────────┘  │  │
    │  │ • clean_data│         │                                          │  │
    │  │ • defect_   │         └──────────────────────────────────────────┘  │
    │  │   data      │                        │                              │
    │  └─────────────┘                        │                              │
    │         ▲                               ▼                              │
    │         │                    ┌────────────────────┐                    │
    │         │                    │    PostgreSQL      │                    │
    │  ┌──────┴──────┐             │                    │                    │
    │  │  Generator  │             │ Tables:            │                    │
    │  │             │             │ • customers        │                    │
    │  └─────────────┘             │ • product_rates    │                    │
    │                              │ • rated_usage      │                    │
    │  ┌─────────────┐             │ • invoices         │                    │
    │  │  Mediation  │─────────────│ • discounts        │                    │
    │  │   Engine    │             │ • payments         │                    │
    │  └─────────────┘             └────────────────────┘                    │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘
```

### Data Flow

| Stage | Input | Output | Technology |
|-------|-------|--------|------------|
| **Generator** | Customer list | Raw CDR/EDR | Kafka Producer |
| **Mediation** | raw_usage_data | clean_usage_data + CSV | Kafka Consumer/Producer |
| **Rating** | normalized_records.csv | rated_usage table | Spark + JDBC |
| **Billing** | rated_usage table | invoices table | Spark + JDBC |

---

##  Components

### 1. Data Generator (`generator/`)

Generates simulated telecom usage records:

- **Voice CDR**: Caller ID, Callee ID, Duration, Cell ID, Technology
- **SMS CDR**: Sender ID, Receiver ID, Cell ID, Technology  
- **Data EDR**: User ID, Data Volume (MB), Session Duration, Technology

Features:
- Configurable event rate (default: 1 event/second)
- Realistic data with Faker library
- Anomaly injection (5% error rate)
- Duplicate simulation (1% rate)

### 2. Mediation Engine (`mediation_engine/`)

Validates and normalizes raw usage data:

**Validation Rules:**
| Rule | Description |
|------|-------------|
| R1 | Record type must be voice, sms, or data |
| R2 | Timestamp must be valid ISO 8601 format |
| R3 | Required fields based on record type |
| R4 | Technology must be 2G, 3G, 4G, 5G, or LTE |

**Output:**
- Clean records → `clean_usage_data` Kafka topic + `normalized_records.csv`
- Defective records → `defectuous_data` Kafka topic + `defectuous_records.csv`

### 3. Rating Engine (`rating_engine/`)

Calculates charges based on tariff plans:

| Service | Formula |
|---------|---------|
| Voice | `duration_sec × unit_price` |
| SMS | `unit_price` (flat rate) |
| Data | `max(0, data_volume_mb - free_units) × unit_price` |

### 4. Billing Engine (`billing_engine/`)

Generates customer invoices:

- Aggregates usage by customer and billing period
- Applies customer-type discounts
- Applies loyalty discounts
- Calculates VAT (20%)
- Adds regulatory fees
- Generates invoice records

---

## 🔧 Prerequisites

- **Docker** 20.10+ and **Docker Compose** 2.0+
- **Make** (optional, for convenience commands)
- **8GB+ RAM** recommended for Spark cluster
- **PostgreSQL JDBC Driver** (postgresql-42.2.27.jar) in `jars/` folder

### Download JDBC Driver

```bash
# Download PostgreSQL JDBC driver
curl -o jars/postgresql-42.2.27.jar https://jdbc.postgresql.org/download/postgresql-42.2.27.jar
```

---

##  Quick Start

### Option 1: Using Make (Recommended)

```bash
# 1. Start infrastructure (Kafka, PostgreSQL, Spark)
make start-infra

# 2. Wait for services to be ready (about 30 seconds)
make status

# 3. Start the pipeline components
make start-generator    # Terminal 1
make start-mediation    # Terminal 2
make start-rating       # Terminal 3 (after mediation produces data)
make start-billing      # Terminal 4 (after rating completes)
```

### Option 2: Using Docker Compose

```bash
# 1. Start infrastructure
docker-compose up -d kafka postgres spark-master spark-worker-1 spark-worker-2

# 2. Start generator
docker-compose --profile generator up -d generator

# 3. Start mediation
docker-compose --profile mediation up -d mediation

# 4. Run rating (after data is generated)
docker-compose --profile rating up rating

# 5. Run billing
docker-compose --profile billing up billing
```

### Option 3: Manual Execution

```bash
# Start infrastructure
docker-compose up -d kafka postgres spark-master spark-worker-1

# Run generator locally
cd generator
pip install -r requirements.txt
python generateur_donnees.py

# Run mediation locally
cd mediation_engine
pip install -r requirements.txt
python mediation_engine.py

# Run rating via Spark
spark-submit --master spark://localhost:7077 \
    --jars jars/postgresql-42.2.27.jar \
    rating_engine/rating.py

# Run billing via Spark
spark-submit --master spark://localhost:7077 \
    --jars jars/postgresql-42.2.27.jar \
    billing_engine/billing.py
```

---

##  Configuration

### Environment Variables (`.env`)

```env
# Kafka Configuration
KAFKA_BROKERS=kafka:29092
KAFKA_RAW_TOPIC=raw_usage_data
KAFKA_CLEAN_TOPIC=clean_usage_data
KAFKA_DEFECTUOUS_TOPIC=defectuous_data

# PostgreSQL Configuration
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=telecom_db
POSTGRES_USER=admin
POSTGRES_PASSWORD=admin123

# Generator Configuration
EVENTS_PER_SECOND=1
ERROR_RATIO=0.05
DISTRIBUTION_VOICE=0.6
DISTRIBUTION_SMS=0.1
DISTRIBUTION_DATA=0.3

# Billing Configuration
VAT_RATE=0.20
REGULATORY_FEE=1.0

# Logging
LOG_LEVEL=INFO
```

### Rate Plans

The system comes with 3 default rate plans:

| Plan | Voice | SMS | Data |
|------|-------|-----|------|
| **Forfait Essentiel** | 0.01 MAD/sec | 0.05 MAD/sms | 0.02 MAD/MB (100MB free) |
| **Forfait Illimité** | Unlimited | Unlimited | 0.01 MAD/MB (2GB free) |
| **Forfait Data** | 0.02 MAD/sec | 0.10 MAD/sms | 0.01 MAD/MB (200MB free) |

---

##  Usage

### Makefile Commands

```bash
# Infrastructure
make start-infra     # Start Kafka, PostgreSQL, Spark
make stop            # Stop all services
make restart         # Restart all services
make status          # Show service status
make logs            # View all logs

# Pipeline
make start-generator  # Start data generator
make start-mediation  # Start mediation engine
make start-rating     # Run rating engine
make start-billing    # Run billing engine
make start-pipeline   # Start full pipeline

# Development
make test            # Run unit tests
make lint            # Run linters
make format          # Format code

# Maintenance
make clean           # Remove containers and volumes
make prune           # Remove unused Docker resources
```

### Accessing Services

| Service | URL | Credentials |
|---------|-----|-------------|
| Spark Master UI | http://localhost:8080 | None |
| Spark Worker UI | http://localhost:8084 | None |
| Kafka REST Proxy | http://localhost:8083 | None |
| PostgreSQL | localhost:5432 | admin / admin123 |

### Querying the Database

```bash
# Connect to PostgreSQL
docker exec -it postgres psql -U admin -d telecom_db

# View customers
SELECT * FROM customers LIMIT 10;

# View rated usage
SELECT * FROM rated_usage WHERE rating_status = 'rated' LIMIT 10;

# View invoices
SELECT * FROM invoices ORDER BY invoice_date DESC LIMIT 10;

# Revenue by region
SELECT * FROM v_revenue_by_region;

# Overdue invoices
SELECT * FROM v_overdue_invoices;
```

---

##  Database Schema

### Entity Relationship Diagram

```
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│  customers   │       │  rate_plans  │       │product_rates │
├──────────────┤       ├──────────────┤       ├──────────────┤
│ customer_id  │──┐    │ rate_plan_id │──┬────│ rate_plan_id │
│ msisdn       │  │    │ plan_name    │  │    │ service_type │
│ customer_type│  │    └──────────────┘  │    │ unit_price   │
│ rate_plan_id │──┘                      │    │ free_units   │
│ status       │                         │    └──────────────┘
└──────────────┘                         │
       │                                 │
       │    ┌──────────────┐            │
       │    │ rated_usage  │            │
       │    ├──────────────┤            │
       └────│ customer_id  │            │
            │ record_type  │────────────┘
            │ charged_amt  │
            │ rating_status│
            └──────────────┘
                   │
                   │    ┌──────────────┐
                   │    │   invoices   │
                   │    ├──────────────┤
                   └────│ customer_id  │
                        │ billing_period│
                        │ total_amount │
                        │ status       │
                        └──────────────┘
```

### Key Tables

| Table | Description | Records |
|-------|-------------|---------|
| `customers` | Customer information | 1,000 seed records |
| `rate_plans` | Tariff plan definitions | 3 plans |
| `product_rates` | Service-specific pricing | 9 records |
| `rated_usage` | Rated usage events | Dynamic |
| `invoices` | Generated invoices | Dynamic |
| `discounts` | Discount rules | 5 rules |
| `payments` | Payment records | Dynamic |
| `audit_log` | Change tracking | Dynamic |
| `mediation_errors` | Error tracking | Dynamic |

---

##  Testing

### Run All Tests

```bash
make test
```

### Run Specific Tests

```bash
# Generator tests
pytest generator/tests/ -v

# Mediation tests
pytest mediation_engine/tests/ -v

# Rating tests
pytest rating_engine/tests/ -v

# Billing tests
pytest billing_engine/tests/ -v
```

### Code Quality

```bash
# Lint code
make lint

# Format code
make format

# Type check
make typecheck
```

---



### Logs

```bash
# View all logs
make logs

# View specific service logs
docker-compose logs -f kafka
docker-compose logs -f postgres
docker-compose logs -f spark-master
```

---

## 📁 Project Structure

```
Telecom-Pipeline/
├── docker-compose.yaml    # Container orchestration
├── .env                   # Environment variables
├── Makefile               # Convenience commands
├── README.md              # This file
├── project_analysis.txt   # Code review report
├── pytest.ini             # Test configuration
│
├── generator/             # Data generator
│   ├── Dockerfile
│   ├── generateur_donnees.py
│   ├── requirements.txt
│   └── tests/
│
├── mediation_engine/      # Mediation processor
│   ├── Dockerfile
│   ├── mediation_engine.py
│   ├── requirements.txt
│   └── tests/
│
├── rating_engine/         # Rating calculator
│   ├── Dockerfile
│   ├── rating.py
│   └── tests/
│
├── billing_engine/        # Invoice generator
│   ├── Dockerfile
│   ├── billing.py
│   └── tests/
│
├── data_base/             # Database initialization
│   └── initializer.sql
│
├── jars/                  # JDBC drivers
│
└── utils/                 # Shared utilities
    ├── database.py
    ├── metrics.py
    └── validators.py
```

---

