"""SQS-triggered Lambda worker for long-running Excel import analysis."""
from __future__ import annotations

import json
import os

os.environ.setdefault("SMS2_DATA_DIR", "/tmp/sms2-data")
os.environ.setdefault("SMS2_BACKUP_DIR", "/tmp/sms2-data/backups")

_required = ("SMS2_DATABASE_URL", "SMS2_S3_BUCKET")
_missing = [name for name in _required if not (os.environ.get(name) or "").strip()]
if _missing:
    raise RuntimeError("Missing import-worker configuration: " + ", ".join(_missing))
if not os.environ["SMS2_DATABASE_URL"].startswith(
        ("postgres://", "postgresql://", "postgresql+psycopg://")):
    raise RuntimeError("SMS2_DATABASE_URL must point to durable PostgreSQL; SQLite is not supported in Lambda.")


def handler(event, context):
    from app.routers.imports import _analyse_batch

    records = event.get("Records", [])
    for record in records:
        payload = json.loads(record.get("body") or "{}")
        _analyse_batch(int(payload["batch_id"]))
    return {"processed": len(records)}
