"""Shared test setup.

Tests use the real PostgreSQL database from DATABASE_URL. Each test runs inside a
transaction that is rolled back afterwards, so tests never leave data behind.
Redis, MinIO and the mock engine's delay are replaced, so tests stay fast and offline.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine, get_db
from app.main import app
from app.predictors.mock import MockPredictor
from app.services import storage
from app.worker.celery_app import celery_app


@pytest.fixture(scope="session")
def migrated() -> None:
    """Apply the Alembic migrations once, which also checks that they work."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def db(migrated: None) -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        # Commits inside the code under test become savepoints, so the rollback undoes them
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def sent_tasks(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Record tasks instead of sending them to Redis."""
    sent: list[tuple] = []
    monkeypatch.setattr(celery_app, "send_task", lambda name, args: sent.append((name, args)))
    return sent


@pytest.fixture(autouse=True)
def stored_files(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """Keep 'uploaded' files in a dict instead of MinIO."""
    files: dict[str, bytes] = {}
    monkeypatch.setattr(storage, "put", files.__setitem__)
    monkeypatch.setattr(MockPredictor, "delay_seconds", 0)
    return files
