from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

def get_session() -> Session:
    database_url = getenv("DATABASE_URL")

    if database_url is None:
        raise RuntimeError("DATABASE_URL is not set")

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    return session_local()
