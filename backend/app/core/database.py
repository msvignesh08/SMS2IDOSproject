import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import DATABASE_URL

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        future=True,
    )
else:
    # Lambda may create many short-lived execution environments. Keep one
    # connection per environment and validate it before reuse so the service
    # does not exhaust the managed PostgreSQL connection limit.
    engine = create_engine(
        DATABASE_URL,
        connect_args={"sslmode": os.environ.get("SMS2_DB_SSLMODE", "require")},
        pool_pre_ping=True,
        pool_recycle=int(os.environ.get("SMS2_DB_POOL_RECYCLE", "300")),
        pool_size=int(os.environ.get("SMS2_DB_POOL_SIZE", "1")),
        max_overflow=int(os.environ.get("SMS2_DB_MAX_OVERFLOW", "0")),
        future=True,
    )

if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")   # production continuity: crash-safe
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
