"""
SQLAlchemy engine, session factory, et Base déclarative.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    """Base déclarative pour tous les modèles SQLAlchemy."""

    pass


def get_db():
    """Dependency FastAPI : fournit une session BDD par requête."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
