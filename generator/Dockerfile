FROM python:3.11-slim

WORKDIR /app

# Copy your generator code and requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY generateur_donnees.py .

CMD ["python", "generateur_donnees.py"]
