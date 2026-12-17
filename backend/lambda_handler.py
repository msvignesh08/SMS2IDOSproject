"""AWS Lambda entry point for SMS-2 IDOS (API Gateway HTTP API v2)."""
import os

# Lambda's writable filesystem is /tmp; PostgreSQL and S3 hold durable data.
os.environ.setdefault("SMS2_DATA_DIR", "/tmp/sms2-data")
os.environ.setdefault("SMS2_BACKUP_DIR", "/tmp/sms2-data/backups")

_required = ("SMS2_DATABASE_URL", "SMS2_CORS_ORIGINS", "SMS2_ADMIN_PASSWORD",
             "SMS2_SEED_PASSWORD", "SMS2_S3_BUCKET", "SMS2_IMPORT_QUEUE_URL",
             "SMS2_PLANT_TZ")
_missing = [name for name in _required if not (os.environ.get(name) or "").strip()]
if _missing:
    raise RuntimeError("Missing required SMS2 Lambda configuration: " + ", ".join(_missing))
if len(os.environ["SMS2_ADMIN_PASSWORD"]) < 12 or len(os.environ["SMS2_SEED_PASSWORD"]) < 12:
    raise RuntimeError("SMS2_ADMIN_PASSWORD and SMS2_SEED_PASSWORD must each be at least 12 characters.")

from mangum import Mangum
from app.main import app

handler = Mangum(app, lifespan="auto")
