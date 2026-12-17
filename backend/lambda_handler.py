"""AWS Lambda entry point for SMS-2 IDOS (API Gateway HTTP API v2)."""
import os

# Lambda's writable filesystem is /tmp; PostgreSQL is still required for durable data.
os.environ.setdefault("SMS2_DATA_DIR", "/tmp/sms2-data")
os.environ.setdefault("SMS2_BACKUP_DIR", "/tmp/sms2-data/backups")

from mangum import Mangum
from app.main import app

handler = Mangum(app, lifespan="auto")
