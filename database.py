"""
database.py
------------
Central SQLAlchemy configuration for HMart.

Development uses SQLite (file based, zero-config). Because the code only
talks to the database through SQLAlchemy's ORM/session layer, swapping to a
production database (PostgreSQL / MySQL) later only requires changing the
DATABASE_URL below - no other file needs to change.

Scaling note (see README.md for full details):
    For ~1,00,000 customers/day, replace sqlite:/// with a PostgreSQL URL,
    e.g. postgresql+psycopg2://user:pass@host:5432/hmart and increase
    pool_size/max_overflow accordingly.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "hmart.db")

# SQLite for development. Change this single line to move to Postgres/MySQL.
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # needed only for SQLite
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

Base = declarative_base()


def init_db() -> None:
    """Create all tables if they do not already exist."""
    # Imported here (not at module top) to avoid circular imports between
    # database.py and models.py
    import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_session():
    """Return a new SQLAlchemy session. Caller is responsible for closing it."""
    return SessionLocal()
