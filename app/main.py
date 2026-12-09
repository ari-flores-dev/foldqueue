"""FastAPI app: routers and the health check."""

import redis
from fastapi import FastAPI, Response
from sqlalchemy import text

from app.api import jobs
from app.config import settings
from app.db import engine

app = FastAPI(title="FoldQueue")
app.include_router(jobs.router)


def check_database() -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def check_redis() -> None:
    redis.Redis.from_url(settings.redis_url, socket_timeout=2).ping()


@app.get("/health")
def health(response: Response) -> dict[str, str]:
    """Report whether the API can reach PostgreSQL and Redis. 503 if either is down."""
    results = {}
    for name, check in {"database": check_database, "redis": check_redis}.items():
        try:
            check()
            results[name] = "ok"
        except Exception:
            results[name] = "unavailable"

    healthy = all(status == "ok" for status in results.values())
    if not healthy:
        response.status_code = 503
    return {"status": "ok" if healthy else "degraded", **results}
