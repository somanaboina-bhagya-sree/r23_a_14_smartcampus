from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema(eng=None):
    """Tiny upgrade step for databases created before roll numbers existed (dev SQLite or Postgres).
    Production Postgres should use `alembic upgrade head`; this is safe to run alongside it."""
    eng = eng or engine
    insp = inspect(eng)
    if "users" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("users")}
    if "roll_no" not in cols:
        with eng.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN roll_no VARCHAR(30)"))
    if "photo_path" not in cols:
        with eng.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN photo_path VARCHAR(500)"))
    if "last_password_change" not in cols:
        with eng.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN last_password_change TIMESTAMP WITH TIME ZONE"))
    if "complaints" in insp.get_table_names() and "deleted_at" not in {c["name"] for c in insp.get_columns("complaints")}:
        with eng.begin() as conn:
            conn.execute(text("ALTER TABLE complaints ADD COLUMN deleted_at TIMESTAMP WITH TIME ZONE"))
    with eng.begin() as conn:
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_roll_no ON users (roll_no)"))
