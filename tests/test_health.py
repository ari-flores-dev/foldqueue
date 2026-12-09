"""Health check tests. The real database and Redis are replaced so tests run anywhere."""

import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def fail() -> None:
    raise ConnectionError("down")


def test_health_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "check_database", lambda: None)
    monkeypatch.setattr(main, "check_redis", lambda: None)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


def test_health_reports_503_when_redis_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "check_database", lambda: None)
    monkeypatch.setattr(main, "check_redis", fail)

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "ok", "redis": "unavailable"}
