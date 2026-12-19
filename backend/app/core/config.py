"""
SMS-2 IDOS — CONFIGURATION (Configuration over Coding — LAW-5)
Environment-driven. SQLite remains the local-development default; hosted
Cloudflare deployments must explicitly provide PostgreSQL.
"""
import os

APP_NAME = "SMS-2 IDOS"
APP_VERSION = "1.0"
APP_MOTTO = "People First. Production Always. Knowledge Forever."

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.environ.get("SMS2_DATA_DIR", os.path.join(BASE_DIR, "data"))
os.makedirs(DATA_DIR, exist_ok=True)

_DEFAULT_DB = f"sqlite:///{os.path.join(DATA_DIR, 'sms2_idos.db')}"
_configured_db = (os.environ.get("SMS2_DATABASE_URL") or "").strip()
if not _configured_db and (os.environ.get("SMS2_REQUIRE_DATABASE_URL") or "").strip() == "1":
    raise RuntimeError(
        "SMS2_DATABASE_URL is required in hosted mode; refusing to start on ephemeral SQLite."
    )
DATABASE_URL = _configured_db or _DEFAULT_DB

# Normalize managed-host PostgreSQL URLs to the installed Psycopg 3 driver.
if DATABASE_URL.startswith(("postgres://", "postgresql://")):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.split("://", 1)[1]

SESSION_HOURS = int(os.environ.get("SMS2_SESSION_HOURS", "12"))
BACKUP_DIR = os.environ.get("SMS2_BACKUP_DIR", os.path.join(DATA_DIR, "backups"))
os.makedirs(BACKUP_DIR, exist_ok=True)

# AI adapter: 'none' (deterministic engines only — always available) or 'cloud'.
AI_PROVIDER = os.environ.get("SMS2_AI_PROVIDER", "none")
