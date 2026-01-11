FROM bitnami/spark:3.1

USER root

WORKDIR /app

# Copy application code
COPY billing.py .
COPY requirements.txt .

# Environment variables - passwords should be passed at runtime via docker-compose
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=telecom_db
ENV POSTGRES_USER=admin
# ISSUE #9/11 FIX: Remove hardcoded password, use runtime env vars
ENV SPARK_MASTER_URL=spark://spark-master:7077
ENV VAT_RATE=0.20
ENV REGULATORY_FEE=1.0

USER 1001

CMD ["spark-submit", "--master", "spark://spark-master:7077", \
     "--jars", "/home/spark/jars/postgresql-42.2.27.jar", \
     "/app/billing.py"]
