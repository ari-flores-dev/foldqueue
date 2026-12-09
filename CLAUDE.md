# FoldQueue

Python backend that runs protein structure predictions as background jobs.
Full plan: docs/PLAN.md. Build one milestone at a time.

## Stack
Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL 16,
Celery + Redis, MinIO (S3), httpx, Biopython, pytest, respx, ruff, mypy, Docker Compose.

## Rules
- Routes call services; only services touch the database; only predictors call engines.
- Every engine implements app/predictors/base.py `Predictor`.
- Slow work never runs in a request: create a job, return 202, run it in Celery.
- All external HTTP calls use httpx with explicit timeouts.
- Retry only retryable errors (timeouts, 429, 5xx) with exponential backoff and jitter.
- Tasks must be idempotent: running one twice must not duplicate rows or files.
- Settings come from environment variables via app/config.py; never hard-code secrets.
- Validate sequences at the API boundary; return 422 with a clear message.
- New logic gets a pytest test. Mock network calls with respx; never hit real APIs in tests.
- Keep it simple: no abstractions or features the current milestone does not need.

## Machine
The GPU worker runs natively on the host with concurrency 1; never exceed GPU_MAX_RESIDUES.
The repo is public: never commit .env, data/ or unpublished results.

## Commands
- Start: docker compose up --build
- Tests: docker compose run --rm api pytest
- Lint: ruff check . && ruff format --check .
- New migration: docker compose run --rm api alembic revision --autogenerate -m "msg"
