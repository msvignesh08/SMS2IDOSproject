FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SMS2_FRONTEND_DIR=/app/frontend \
    SMS2_REQUIRE_DATABASE_URL=1 \
    SMS2_PLANT_TZ=Asia/Kolkata \
    SMS2_CORS_ORIGINS="" \
    SMS2_DATA_DIR=/tmp/sms2-data \
    SMS2_BACKUP_DIR=/tmp/sms2-data/backups \
    SMS2_DB_SSLMODE=require \
    SMS2_DB_POOL_SIZE=1 \
    SMS2_DB_MAX_OVERFLOW=0 \
    SMS2_DB_POOL_RECYCLE=300

WORKDIR /app

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY backend/app /app/app
COPY frontend /app/frontend

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
