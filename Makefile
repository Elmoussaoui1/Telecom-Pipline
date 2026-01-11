# ===========================================
# TELECOM PIPELINE - MAKEFILE
# ===========================================

.PHONY: help start stop restart logs clean build \
        start-infra start-generator start-mediation start-rating start-billing \
        status ps

# Default target
help:
	@echo "============================================="
	@echo "  TELECOM PIPELINE - AVAILABLE COMMANDS"
	@echo "============================================="
	@echo ""
	@echo "Infrastructure Commands:"
	@echo "  make start-infra    - Start Kafka, PostgreSQL, and Spark"
	@echo "  make stop           - Stop all services"
	@echo "  make restart        - Restart all services"
	@echo "  make status         - Show service status"
	@echo "  make logs           - View logs (all services)"
	@echo ""
	@echo "Pipeline Commands:"
	@echo "  make start-generator  - Start data generator"
	@echo "  make start-mediation  - Start mediation engine"
	@echo "  make start-rating     - Start rating engine"
	@echo "  make start-billing    - Start billing engine"
	@echo "  make start-pipeline   - Start full pipeline"
	@echo ""
	@echo "Build Commands:"
	@echo "  make build          - Build all Docker images"
	@echo "  make build-generator - Build generator image"
	@echo "  make build-mediation - Build mediation image"
	@echo ""
	@echo "Maintenance Commands:"
	@echo "  make clean          - Remove all containers and volumes"
	@echo "  make prune          - Remove unused Docker resources"
	@echo ""

# ===========================================
# INFRASTRUCTURE
# ===========================================

start-infra:
	@echo "Starting infrastructure services..."
	docker-compose up -d kafka postgres spark-master spark-worker-1 spark-worker-2
	@echo "Waiting for services to be healthy..."
	@sleep 30
	@echo "Infrastructure is ready!"

stop:
	@echo "Stopping all services..."
	docker-compose --profile generator --profile mediation --profile rating --profile billing down
	@echo "All services stopped."

restart: stop start-infra
	@echo "Services restarted."

status:
	@echo "Service Status:"
	@docker-compose ps

ps: status

logs:
	docker-compose logs -f

logs-kafka:
	docker-compose logs -f kafka

logs-postgres:
	docker-compose logs -f postgres

logs-spark:
	docker-compose logs -f spark-master spark-worker-1 spark-worker-2

# ===========================================
# PIPELINE SERVICES
# ===========================================

start-generator:
	@echo "Starting data generator..."
	docker-compose --profile generator up -d generator
	@echo "Generator started. View logs with: docker-compose logs -f generator"

start-mediation:
	@echo "Starting mediation engine..."
	docker-compose --profile mediation up -d mediation
	@echo "Mediation started. View logs with: docker-compose logs -f mediation"

start-rating:
	@echo "Starting rating engine..."
	docker-compose --profile rating up -d rating
	@echo "Rating started. View logs with: docker-compose logs -f rating"

start-billing:
	@echo "Starting billing engine..."
	docker-compose --profile billing up -d billing
	@echo "Billing started. View logs with: docker-compose logs -f billing"

start-pipeline: start-infra
	@echo "Starting full pipeline..."
	@sleep 10
	docker-compose --profile generator --profile mediation up -d
	@echo "Pipeline started!"

stop-generator:
	docker-compose --profile generator stop generator

stop-mediation:
	docker-compose --profile mediation stop mediation

# ===========================================
# BUILD
# ===========================================

build:
	@echo "Building all Docker images..."
	docker-compose build
	@echo "Build complete!"

build-generator:
	docker-compose build generator

build-mediation:
	docker-compose build mediation

build-rating:
	docker-compose build rating

build-billing:
	docker-compose build billing

# ===========================================
# MAINTENANCE
# ===========================================

clean:
	@echo "Removing all containers, volumes, and images..."
	docker-compose --profile generator --profile mediation --profile rating --profile billing down -v --rmi local
	@echo "Cleanup complete!"

prune:
	@echo "Pruning unused Docker resources..."
	docker system prune -f
	@echo "Prune complete!"

# ===========================================
# DATABASE
# ===========================================

db-shell:
	docker-compose exec postgres psql -U admin -d telecom_db

db-reset:
	@echo "Resetting database..."
	docker-compose exec postgres psql -U admin -d telecom_db -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	docker-compose exec postgres psql -U admin -d telecom_db -f /docker-entrypoint-initdb.d/01_initializer.sql
	@echo "Database reset complete!"

# ===========================================
# KAFKA
# ===========================================

kafka-topics:
	docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list

kafka-create-topics:
	docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --create --topic raw_usage_data --partitions 3 --replication-factor 1 --if-not-exists
	docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --create --topic clean_usage_data --partitions 3 --replication-factor 1 --if-not-exists
	docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --create --topic defectuous_data --partitions 3 --replication-factor 1 --if-not-exists
	@echo "Kafka topics created!"

kafka-consume-raw:
	docker-compose exec kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic raw_usage_data --from-beginning

kafka-consume-clean:
	docker-compose exec kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic clean_usage_data --from-beginning

# ===========================================
# TESTING
# ===========================================

test:
	@echo "Running all tests..."
	python -m pytest -v
	@echo "Tests complete!"

test-generator:
	@echo "Running generator tests..."
	python -m pytest generator/tests/ -v

test-mediation:
	@echo "Running mediation tests..."
	python -m pytest mediation_engine/tests/ -v

test-rating:
	@echo "Running rating tests..."
	python -m pytest rating_engine/tests/ -v

test-billing:
	@echo "Running billing tests..."
	python -m pytest billing_engine/tests/ -v

test-utils:
	@echo "Running utility tests..."
	python -m pytest utils/tests/ -v

test-coverage:
	@echo "Running tests with coverage..."
	python -m pytest --cov=. --cov-report=html --cov-report=term-missing
	@echo "Coverage report generated in htmlcov/"

# ===========================================
# CODE QUALITY
# ===========================================

lint:
	@echo "Running linters..."
	python -m flake8 generator/ mediation_engine/ rating_engine/ billing_engine/ utils/
	@echo "Linting complete!"

format:
	@echo "Formatting code..."
	python -m black generator/ mediation_engine/ rating_engine/ billing_engine/ utils/
	python -m isort generator/ mediation_engine/ rating_engine/ billing_engine/ utils/
	@echo "Formatting complete!"

format-check:
	@echo "Checking code format..."
	python -m black --check generator/ mediation_engine/ rating_engine/ billing_engine/ utils/
	python -m isort --check-only generator/ mediation_engine/ rating_engine/ billing_engine/ utils/

typecheck:
	@echo "Running type checks..."
	python -m mypy generator/ mediation_engine/ rating_engine/ billing_engine/ utils/
	@echo "Type checking complete!"

quality: lint format-check typecheck
	@echo "All quality checks passed!"

# ===========================================
# DEVELOPMENT SETUP
# ===========================================

install-dev:
	@echo "Installing development dependencies..."
	pip install -r requirements-dev.txt
	@echo "Development dependencies installed!"

setup-dev: install-dev
	@echo "Development environment ready!"
