# FoldQueue - Protein Structure Job Service Plan

Dec 8, 2026 · @Ari Flores

FoldQueue is a Python backend that accepts protein sequences, runs structure predictions as background jobs, stores confidence scores and structure files, and notifies you when results are ready. It turns your AlphaFold research workflow into production-style software and covers the FastAPI, PostgreSQL, task-queue, webhook and Docker skills backend jobs ask for.

## Goal and scope

Version 1 does two things end to end: predict a single-chain structure from a sequence, and import AlphaFold results you already have, both as tracked background jobs.

**Version 1 (build first)**

- Submit a protein sequence; a worker predicts its structure and stores the structure file and per-residue confidence (pLDDT).
- Import AlphaFold output files (for example your Calmodulin-1 or TGF-β1 runs) and parse their confidence scores, so multimer results work without a GPU.
- Track each job's status, retry failures, and send a signed webhook when a job finishes.
- Summarize results: mean pLDDT, low-confidence regions, and a CSV export for your research.
- Run everything locally with one `docker compose up`, with tests and a clear README.

**Later versions**

- Batch runs: queue many sequences at once and rank results.
- Compare two runs of the same protein (for example TGF-β1 alone vs. bound to its receptors).
- A small web page with a 3D viewer such as Mol\*.
- User accounts, API keys and a cloud deployment.

**Out of scope:** training models or running full AlphaFold locally; both need hardware and databases far beyond a laptop.

## Architecture

&#91;embedded content: FoldQueue architecture · API, queue, two workers, storage\]

The API never runs a prediction itself. Quick network jobs go to the CPU worker; heavy multimer jobs go to a separate `gpu` queue so the GPU runs one at a time. Everything runs in Docker Compose except, at first, the GPU worker, which runs directly on the host.

## Prediction engines

Start with the free ESMFold API and AlphaFold result imports; hide every engine behind one `Predictor` interface so swapping or adding engines never touches the API code.

| Engine | What it returns | Limits | Role in FoldQueue |
| --- | --- | --- | --- |
| [ESMFold via ESM Atlas API](https://github.com/facebookresearch/esm) | PDB file with pLDDT in the B-factor column, from a raw-sequence POST | Single chain only; about 400 residues max; no API key, no uptime promise | Fast default for single chains; its flakiness is a real reason to build retries |
| [ColabFold](https://pypi.org/project/colabfold/) on a local GPU | AlphaFold2 monomer and multimer models plus pLDDT, PAE and ipTM, using MSAs from the ColabFold MMseqs2 server | VRAM caps total residues per job (16 GB GPUs reach about 900–1,400); minutes per job, not seconds; Linux or WSL2 | GPU engine for complexes such as TGF-β1 with its receptors |
| [ESMFold via NVIDIA NIM](https://build.nvidia.com/meta/esmfold) | Same model through a hosted endpoint | Needs a free API key; trial terms | Backup engine if ESM Atlas is down |
| [AlphaFold DB API](https://www.ebi.ac.uk/training/online/courses/alphafold/accessing-and-predicting-protein-structures-with-alphafold/accessing-predicted-protein-structures-in-the-alphafold-database/whats-the-best-way-to-access-the-database/) | Precomputed structure and PAE files by UniProt ID (`/api/prediction/{id}`) | Monomers only; one structure per protein | Fast lookup: skip prediction when a known protein is already solved |
| [AlphaFold Server import](https://www.ebi.ac.uk/training/online/courses/alphafold/alphafold-3-and-alphafold-server/alphafold-server-your-gateway-to-alphafold-3/interpreting-results-from-alphafold-server) | Zip of 5 ranked mmCIF models plus `summary_confidences` and `full_data` JSON (pLDDT, PAE, pTM, ipTM) | You run the job on the website; no public prediction API | Imports your AlphaFold 3 runs for comparison |
| `MockPredictor` | A fixed test structure after a short delay | Not real science | Tests and local development without network calls |

ESMFold is not worth running locally on a consumer GPU: the full model needs about 16 GB of VRAM. ColabFold's AlphaFold2 model is much smaller and fits moderate sizes on smaller cards.

Calmodulin-1 fits within the ESMFold API limit. Full-length TGF-β receptors are longer than 400 residues, and a full-length TGF-β1 dimer with both receptors is far beyond a consumer GPU, so full-length complexes run on AlphaFold Server and come in as imports.

## Job routing

The service picks the engine automatically from length and chain count; you can override it per job.

| Job | Engine | Example |
| --- | --- | --- |
| Known UniProt protein, single chain | AlphaFold DB lookup | Wild-type Calmodulin-1 |
| Single chain up to 400 residues, quick preview | ESMFold API (CPU worker) | Calmodulin-1 variants |
| Single chain or complex up to `GPU_MAX_RESIDUES` total | ColabFold (GPU worker) | One full-length TGF-β receptor |
| Anything larger | Rejected with 422 and a pointer to AlphaFold Server; then imported | Full-length TGF-β1 dimer with both receptors |

## Tech stack

Every tool matches a common requirement in backend job listings.

| Layer | Tool | Proves |
| --- | --- | --- |
| Language | Python 3.12 | Python proficiency |
| API | FastAPI + Pydantic v2 | FastAPI, REST design, validation |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic migrations | Schema design, SQL, migrations |
| Job queue | Celery with Redis as broker | Background tasks, task state, retries |
| HTTP client | `httpx` with timeouts | Third-party API integration |
| Structure parsing | Biopython (PDB and mmCIF parsers) | Domain depth; parsing real scientific files |
| File storage | MinIO (S3-compatible), via `boto3` | Object storage |
| Containers | Docker + Docker Compose | Docker, Linux |
| Tests | `pytest`, FastAPI `TestClient`, `respx` for mocking HTTP | Clean code, testing |
| Quality | `ruff` (lint + format), `mypy` | Code quality habits |
| CI | GitHub Actions running tests on every push | Git workflow, automation |

## Data model

Six tables: proteins hold sequences, jobs track work, predictions hold results, and files live in object storage with only their keys in PostgreSQL.

| Table | Key columns | Notes |
| --- | --- | --- |
| `proteins` | `id`, `name`, `sequence`, `sequence_hash` (unique), `uniprot_id` (nullable), `created_at` | Hash the sequence so the same protein is stored once |
| `jobs` | `id`, `protein_id` FK, `kind` (`predict` / `import` / `lookup`), `engine`, `status`, `attempts`, `max_attempts`, `error`, `idempotency_key` (unique, nullable), `callback_url`, `created_at`, `started_at`, `finished_at` | Index `status` and `created_at` |
| `predictions` | `id`, `job_id` FK, `protein_id` FK, `rank`, `mean_plddt`, `ptm`, `iptm` (nullable), `structure_key`, `format` (`pdb` / `cif`) | One row per ranked model; AlphaFold Server imports give 5 |
| `residue_scores` | `prediction_id` FK, `chain`, `residue_index`, `residue_name`, `plddt` | Enables queries like "all residues below 50"; primary key on the first three columns |
| `chains` | `id`, `prediction_id` FK, `chain_id`, `protein_id` FK | Maps multimer chains, for example two TGF-β1 chains plus receptors |
| `webhook_deliveries` | `id`, `job_id` FK, `event_id` (unique), `status_code`, `attempts`, `next_retry_at`, `delivered_at` | Audit trail and retry state for callbacks |

Raw files (PDB, mmCIF, PAE JSON, uploaded zips) go to the `structures` bucket in MinIO under keys like `jobs/{job_id}/rank_0.cif`.

## API endpoints

All routes live under `/v1`; anything slow returns `202 Accepted` with a job id instead of waiting.

| Method | Path | Does | Returns |
| --- | --- | --- | --- |
| `POST` | `/v1/jobs/predict` | Body: `name`, `sequence`, optional `engine`, `callback_url`; header `Idempotency-Key` | 202 + job |
| `POST` | `/v1/jobs/import` | Multipart upload of an AlphaFold Server zip | 202 + job |
| `POST` | `/v1/jobs/lookup` | Body: `uniprot_id`; fetches from AlphaFold DB | 202 + job |
| `GET` | `/v1/jobs` | List jobs; filter `?status=`, paginate `?limit=&cursor=` | 200 |
| `GET` | `/v1/jobs/{id}` | Job status, attempts, error | 200 / 404 |
| `POST` | `/v1/jobs/{id}/cancel` | Cancel a queued or running job | 200 / 409 |
| `GET` | `/v1/proteins/{id}` | Protein with its predictions | 200 / 404 |
| `GET` | `/v1/predictions/{id}` | Scores and summary | 200 / 404 |
| `GET` | `/v1/predictions/{id}/structure` | Download the PDB or mmCIF file | 200 file |
| `GET` | `/v1/predictions/{id}/residues.csv` | Per-residue pLDDT as CSV for your research | 200 file |
| `GET` | `/v1/predictions/{id}/low-confidence?below=50` | Residue ranges under a pLDDT threshold | 200 |
| `GET` | `/health` | Checks the API, database and Redis | 200 / 503 |

Validate sequences at the boundary: only the 20 standard amino-acid letters (plus X), 16–2,700 residues, and an engine-specific maximum (400 for the ESMFold API). Invalid input returns 422 with a clear message.

## Job lifecycle and reliability

&#91;embedded content: Job states · 5 states, 5 transitions\]

Every state change is written to PostgreSQL with a timestamp, so a restarted worker never loses track of a job.

- **Retryable errors:** timeouts, connection errors, HTTP 429 and 5xx from an engine. Wait about 2, 4, then 8 seconds plus random jitter; give up after `max_attempts` (default 3).
- **Non-retryable errors:** invalid sequence, sequence too long for the engine, GPU out of memory, a corrupt upload. Fail at once with a clear `error` message.
- **Idempotency:** a repeated `Idempotency-Key` returns the original job instead of creating a new one. Tasks check the job's status before working and write files under the job id, so a task that runs twice overwrites rather than duplicates.
- **Cancelling:** `queued` jobs move straight to `cancelled`; `running` jobs are flagged and stop at the next checkpoint.
- **Stuck jobs:** a periodic task marks jobs `running` for longer than their engine's time limit as failed (for example 15 minutes for ESMFold, a few hours for ColabFold).
- **Webhooks:** on `succeeded` or `failed`, send a JSON event signed with an HMAC-SHA256 header and a unique `event_id`. Retry failed deliveries with backoff and log each attempt in `webhook_deliveries`.

## Repository layout

One repo, `foldqueue`, split by layer so routes never talk to engines directly.

```text
foldqueue/
├── CLAUDE.md                 # project rules for Claude Code
├── README.md                 # what it is, architecture, how to run
├── docker-compose.yml        # api, worker, postgres, redis, minio
├── Dockerfile
├── pyproject.toml            # deps, ruff, mypy, pytest config
├── .env.example              # every setting, no real secrets
├── alembic/                  # database migrations
├── app/
│   ├── main.py               # FastAPI app, routers, /health
│   ├── config.py             # settings from environment (pydantic-settings)
│   ├── db.py                 # engine and session dependency
│   ├── models.py             # SQLAlchemy tables
│   ├── schemas.py            # Pydantic request/response models
│   ├── api/
│   │   ├── jobs.py
│   │   ├── proteins.py
│   │   └── predictions.py
│   ├── services/
│   │   ├── jobs.py           # create job, state changes, idempotency
│   │   ├── storage.py        # MinIO upload/download
│   │   └── webhooks.py       # sign and send callbacks
│   ├── predictors/
│   │   ├── base.py           # Predictor interface + errors
│   │   ├── mock.py
│   │   ├── esmfold_api.py
│   │   └── alphafold_db.py
│   ├── parsing/
│   │   ├── structures.py     # pLDDT from PDB B-factors and mmCIF
│   │   └── af_server.py      # AlphaFold Server zip import
│   └── worker/
│       ├── celery_app.py
│       └── tasks.py          # run_prediction, run_import, deliver_webhook
└── tests/
    ├── fixtures/             # small PDB, mmCIF and AF Server zip samples
    ├── test_api.py
    ├── test_parsing.py
    └── test_tasks.py
```

## Build milestones

Seven milestones, each ending in a working, committed state; push to GitHub after every one so the history shows steady progress.

### 1. Skeleton that runs

- [ ] Create the public GitHub repo with an MIT license and a .gitignore excluding .env and data/. Add `pyproject.toml`, `ruff`, `pytest`, and `CLAUDE.md`
- [ ] Docker Compose with API, PostgreSQL and Redis; `GET /health` checks both
- [ ] GitHub Actions runs lint and tests on every push

### 2. Data model and synchronous API

- [ ] SQLAlchemy models and the first Alembic migration
- [ ] `POST /v1/jobs/predict` saves a protein and a `queued` job; `GET /v1/jobs/{id}` reads it
- [ ] Sequence validation with 422 errors; tests for good and bad input

### 3. Worker and mock predictor

- [ ] Celery worker in Compose; `run_prediction` task moves jobs `queued` → `running` → `succeeded`
- [ ] `Predictor` interface and `MockPredictor`; MinIO bucket for structure files
- [ ] Parse pLDDT from PDB B-factors into `residue_scores`; test with a fixture file

### 4. Real engines and reliability

- [ ] `ESMFoldAPIPredictor` with `httpx` timeouts
- [ ] Retries with exponential backoff and jitter; non-retryable errors fail at once
- [ ] Idempotency keys; cancel endpoint; `AlphaFoldDBPredictor` for UniProt lookups
- [ ] Tests that mock the HTTP calls with `respx`, including timeouts and 500s

### 5. AlphaFold Server import and research outputs

- [ ] Upload endpoint; parse the 5 ranked mmCIF models and their confidence JSON (pLDDT, PAE, pTM, ipTM)
- [ ] Chain mapping for multimers; import one of your real TGF-β1 runs
- [ ] CSV export and low-confidence region endpoint

### 6. Webhooks and polish

- [ ] HMAC-signed webhooks with event ids and delivery retries
- [ ] README: architecture diagram, setup in 3 commands, example `curl` calls, screenshots
- [ ] Add FoldQueue to your resume and pin the repo on GitHub

### 7. GPU worker with ColabFold

- [ ] Install LocalColabFold with its pixi-based installer and confirm one prediction runs on the GPU
- [ ] Add a `gpu` Celery queue served by one worker with concurrency 1, so only one job uses the GPU at a time
- [ ] `ColabFoldPredictor` runs `colabfold_batch` as a subprocess with a timeout; parse its ranked models, pLDDT, PAE and ipTM
- [ ] Route jobs with the Job routing rules; reject jobs over GPU\_MAX\_RESIDUES with a message pointing to AlphaFold Server import
- [ ] Handle out-of-memory errors as non-retryable failures
- [ ] Run a length sweep (about 300, 500, 700 and 900 residues), set GPU\_MAX\_RESIDUES to the largest that finishes, then compare full-length single chains with your AlphaFold 3 runs

## Starting in Claude Code

Work one milestone per session: plan first, build, run the tests, then commit. Read every diff before accepting it, because interviewers will ask you to explain this code.

1. Create an empty folder `foldqueue`, run `git init`, and open Claude Code in it.
2. Save the block below as `CLAUDE.md` in the folder. Claude Code reads it at the start of every session.
3. Export this plan as Markdown and save it as `docs/PLAN.md`, so Claude Code can read the milestones.
4. Paste the first prompt, review the plan it proposes, then let it build milestone 1.

```markdown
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
```

**First prompt:**

```text
Read CLAUDE.md and docs/PLAN.md. We are building milestone 1 only:
repo skeleton, pyproject.toml with ruff and pytest, Docker Compose with
the FastAPI app, PostgreSQL and Redis, a GET /health endpoint that checks
both, one passing test, and a GitHub Actions workflow that runs lint and
tests. Propose a short plan and the files you will create, then wait for
my go-ahead. Explain anything I might be asked about in an interview.
```

## Decisions

- **Your existing runs are AlphaFold 3.** The import parser targets AlphaFold 3 output: mmCIF models plus summary and full confidence JSON, in both the AlphaFold Server zip and local AlphaFold 3 folder layouts.
- **The GPU worker runs on the host first.** GPU access inside Docker needs the NVIDIA Container Toolkit and can come later.
- **Proteins are full length.** Full-length complexes run on AlphaFold Server and are imported; the local GPU handles full-length single chains; the ESMFold API only handles short chains like Calmodulin-1.
- **The repo is public from day one.** Commit only public sequences and test fixtures (for example AlphaFold DB structures); keep unpublished results in a git-ignored `data/` folder and secrets in `.env`.

## Sources

- [ESM repository: ESMFold and the ESM Atlas fold API](https://github.com/facebookresearch/esm)
- [ESMFold on NVIDIA build](https://build.nvidia.com/meta/esmfold)
- [Hugging Face ESMFold notebook (GPU memory notes)](https://cocalc.com/github/huggingface/notebooks/blob/main/examples/protein_folding.ipynb)
- [ColabFold on PyPI (LocalColabFold, length limits)](https://pypi.org/project/colabfold/)
- [EMBL-EBI: accessing the AlphaFold Database](https://www.ebi.ac.uk/training/online/courses/alphafold/accessing-and-predicting-protein-structures-with-alphafold/accessing-predicted-protein-structures-in-the-alphafold-database/whats-the-best-way-to-access-the-database/)
- [EMBL-EBI: interpreting AlphaFold Server results](https://www.ebi.ac.uk/training/online/courses/alphafold/alphafold-3-and-alphafold-server/alphafold-server-your-gateway-to-alphafold-3/interpreting-results-from-alphafold-server)

* [NVIDIA: CUDA on WSL user guide and limitations](https://docs.nvidia.com/cuda//wsl-user-guide/index.html)
* [LocalColabFold](https://www.github.com/YoshitakaMo/localcolabfold)
