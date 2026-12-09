# FoldQueue

A Python backend that accepts protein sequences, runs structure predictions as
background jobs, and stores per-residue confidence (pLDDT) and structure files.

Status: **milestone 3** (worker and mock predictor). See [docs/PLAN.md](docs/PLAN.md) for the full plan.

## Run it

```bash
docker compose up --build
curl localhost:8000/health
# {"status":"ok","database":"ok","redis":"ok"}
```

`/health` returns 503 if PostgreSQL or Redis can't be reached.

Submit a job and read it back:

```bash
curl -X POST localhost:8000/v1/jobs/predict -H 'Content-Type: application/json' \
  -d '{"name": "Calmodulin-1", "sequence": "MADQLTEEQIAEFKEAFSLFDKDGDGTITTKELGTVMRSL", "engine": "mock"}'
# 202 {"id":1,"status":"queued",...}

curl localhost:8000/v1/jobs/1
# "status":"running", then "succeeded" a few seconds later
```

A Celery worker picks up each job, runs the engine, saves the structure file to MinIO
(browse it at http://localhost:9001, user `foldqueue`, password `foldqueue-dev-secret`)
and stores per-residue pLDDT in PostgreSQL. Only the `mock` engine exists so far; real
engines arrive in milestone 4, and until then other engines fail with a clear error.
Interactive API docs are at http://localhost:8000/docs.

## Develop

```bash
docker compose run --rm api pytest          # tests (need PostgreSQL running)
ruff check . && ruff format --check .       # lint
```

GitHub Actions runs lint and tests on every push.

## Stack so far

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Celery + Redis 7,
MinIO, Biopython, Docker Compose, pytest, ruff.

## License

MIT
