FROM python:3.11-slim

WORKDIR /app

# Install Python dependencies first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application, semantic definitions, dbt schema descriptions, and pre-built DuckDB
COPY app/ ./app/
COPY semantic/ ./semantic/
COPY dbt/models/marts/schema.yml ./dbt/models/marts/schema.yml
COPY data/analytics.duckdb ./data/analytics.duckdb
COPY data/ad_clicks.csv ./data/ad_clicks.csv

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Use $PORT provided by Render or Cloud Run (defaults to 8000)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
