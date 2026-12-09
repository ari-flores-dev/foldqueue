"""Database engine and the per-request session dependency."""

from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, connect_args={"connect_timeout": 2})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    # Store every datetime with its time zone (timestamptz in PostgreSQL)
    type_annotation_map = {datetime: DateTime(timezone=True)}


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    with SessionLocal() as session:
        yield session
