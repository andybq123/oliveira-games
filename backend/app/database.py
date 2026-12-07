"""Database setup. SQLite by default; set DATABASE_URL for Postgres."""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DEFAULT_URL = "sqlite:///./data/oliveira.db"
DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip() or DEFAULT_URL
if "://" not in DATABASE_URL:
    # v5.5: valor quebrado no .env (ex.: "<redacted>") derrubava a api inteira.
    print("AVISO: DATABASE_URL inválida no .env — usando o SQLite padrão.", flush=True)
    DATABASE_URL = DEFAULT_URL
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
