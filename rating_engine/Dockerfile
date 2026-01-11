FROM bitnami/spark:3.1

USER root

WORKDIR /app

# Copy application code
COPY rating.py .
COPY requirements.txt .

# Create data directory
RUN mkdir -p /app/data

# Environment variables - passwords should be passed at runtime via docker-compose
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=telecom_db
ENV POSTGRES_USER=admin
# ISSUE #9/11 FIX: Remove hardcoded password, use runtime env vars
ENV KAFKA_BROKERS=kafka:29092
ENV KAFKA_CLEAN_TOPIC=clean_usage_data
ENV SPARK_MASTER_URL=spark://spark-master:7077
ENV DEFAULT_RATE_PLAN_ID=1

USER 1001

CMD ["spark-submit", "--master", "spark://spark-master:7077", \
     "--jars", "/home/spark/jars/postgresql-42.2.27.jar", \
     "/app/rating.py"]
