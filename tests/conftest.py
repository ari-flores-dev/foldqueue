"""Shared test setup.

API tests use the real PostgreSQL database from DATABASE_URL. Each test runs inside a
transaction that is rolled back afterwards, so tests never leave data behind.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine, get_db
from app.main import app


@pytest.fixture(scope="session")
def migrated() -> None:
    """Apply the Alembic migrations once, which also checks that they work."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def client(migrated: None) -> Iterator[TestClient]:
    with engine.connect() as connection:
        transaction = connection.begin()
        # Commits inside the app become savepoints, so the outer rollback undoes them
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        app.dependency_overrides[get_db] = lambda: session
        try:
            yield TestClient(app)
        finally:
            app.dependency_overrides.clear()
            session.close()
            transaction.rollback()
