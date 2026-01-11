FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY mediation_engine.py .

# Create directories for CSV output
RUN mkdir -p /app/data

# Environment variables
ENV KAFKA_BROKERS=kafka:29092
ENV KAFKA_RAW_TOPIC=raw_usage_data
ENV KAFKA_CLEAN_TOPIC=clean_usage_data
ENV KAFKA_DEFECTUOUS_TOPIC=defectuous_data
ENV LOG_LEVEL=INFO

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "from kafka import KafkaConsumer; KafkaConsumer(bootstrap_servers='${KAFKA_BROKERS}')" || exit 1

CMD ["python", "mediation_engine.py"]
