# FoldQueue

A Python backend that accepts protein sequences, runs structure predictions as
background jobs, and stores per-residue confidence (pLDDT) and structure files.

Status: **milestone 1** (skeleton). See [docs/PLAN.md](docs/PLAN.md) for the full plan.

## Run it

```bash
docker compose up --build
curl localhost:8000/health
# {"status":"ok","database":"ok","redis":"ok"}
```

`/health` returns 503 if PostgreSQL or Redis can't be reached.

## Develop

```bash
docker compose run --rm api pytest          # tests
ruff check . && ruff format --check .       # lint
```

GitHub Actions runs lint and tests on every push.

## Stack so far

Python 3.12, FastAPI, PostgreSQL 16, Redis 7, Docker Compose, pytest, ruff.

## License

MIT
