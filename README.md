# AI Software Engineering Workspace — Codebase Ingestion and Analysis Engine

A layered FastAPI and PostgreSQL backend that safely ingests Git repositories, extracts structural code metadata using Python AST analysis, prepares validated indexable chunks, and persists bounded analysis snapshots.

## Project Status

**Active Development — Backend Ingestion & Analysis Foundation (`v0.2.0`)**  
The codebase ingestion, static analysis, persistence, Alembic migration, Docker, security hardening, and CI foundation are implemented and verified. Higher-level AI orchestration, embeddings, RAG, and frontend layers remain on the roadmap.

[![CI](https://github.com/sindhanur-jagadeesh/ai-software-engineering-workspace/actions/workflows/ci.yml/badge.svg)](https://github.com/sindhanur-jagadeesh/ai-software-engineering-workspace/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-D71F00)
![Alembic](https://img.shields.io/badge/Alembic-1.14+-6BA539)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-Lint%20%26%20Format-D7FF64?logo=ruff&logoColor=black)

## Application Preview

Actual interactive API documentation captured from FastAPI Swagger UI against the bundled `demo_sample/` fixture:

### API Overview (Swagger UI)
![Swagger UI API Overview](docs/screenshots/swagger-overview.png)

### Persisted Repository Analysis (`200 OK`)
![Persisted Repository Analysis Response](docs/screenshots/swagger-analysis-response.png)

<details>
<summary>View duplicate processing conflict response (409 Conflict)</summary>

### Duplicate Processing Guard (`409 Conflict`)
![Duplicate Processing Conflict](docs/screenshots/swagger-duplicate-conflict.png)

</details>

## Problem Statement

Before an AI engineering assistant can reason over a codebase, it needs reliable, repeatable, and safe ingestion of repository source code. Ad hoc cloning scripts suffer from unvalidated URLs, inconsistent state transitions under concurrent requests, lost processing outputs, fragile schema changes, and exposure to sensitive files or malformed source.

This backend solves the ingestion and static analysis foundation with layered separation, atomic PostgreSQL state transitions, persisted bounded analysis results, strict acquisition guardrails, and reproducible testing.

## Implemented Features

- **Project & Repository CRUD**: Project-scoped REST APIs across API → Service → Repository → Model layers.
- **Branch-Aware Safe Git Acquisition**: Shallow clones targeting the configured `branch`, validated against strict ref rules, host allowlists, embedded-credential checks, and SSRF IP blocking; resolves and stores the actual `HEAD` commit SHA.
- **Static Code Analysis**: Directory scanning, symlink/sensitive-file exclusion, configurable resource limits, language detection, binary/encoding handling, and Python AST parsing (functions, classes, imports) with graceful `SyntaxError` capture.
- **Chunking & Indexing Preparation**: Line-bounded code chunking, `CodeDocument` construction, `IndexableDocument` generation, and duplicate document-ID collection validation.
- **Persisted Analysis Results**: Stores relational metrics and bounded JSONB/JSON summaries in `repository_analyses`, exposed via `GET .../analysis` and paginated `GET .../analysis/files`.
- **Reliable Processing Lifecycle**: Atomic conditional transitions, stale-processing recovery, attempt-ID supersession protection, metadata-change invalidation, and `409 Conflict` guards.
- **Alembic Migrations**: Version-controlled schema evolution replacing ad hoc DDL upgrades.
- **Docker & CI**: Non-root `Dockerfile`, `compose.yaml` with PostgreSQL 16 healthchecks, Ruff linting/formatting, Pytest with coverage, and GitHub Actions CI.

## System Architecture

```mermaid
flowchart TD
  Client[HTTP Client / Swagger UI]
  API[FastAPI Router & Pydantic Schemas]
  ProjSvc[ProjectService]
  RepoSvc[RepositoryService]
  ProjRepo[ProjectRepository]
  RepoRepo[RepositoryRepository]
  AnaRepo[AnalysisRepository]
  DB[(PostgreSQL / SQLAlchemy)]
  Proc[RepositoryProcessor]
  Acq[RepositoryAcquirer]
  WS[(Isolated Repository Workspace)]
  Idx[Indexing Document Builders]

  Client -->|REST Requests| API
  API --> ProjSvc
  API --> RepoSvc
  ProjSvc --> ProjRepo
  RepoSvc --> ProjRepo
  RepoSvc --> RepoRepo
  RepoSvc --> AnaRepo
  ProjRepo --> DB
  RepoRepo --> DB
  AnaRepo --> DB
  RepoSvc -->|Synchronous Run| Proc
  Proc --> Acq
  Acq -->|git clone --depth| WS
  Proc --> Idx
```

## Repository Processing Pipeline

```mermaid
flowchart LR
  A[Validate URL & Branch] --> B[Shallow Git Clone]
  B --> C[Resolve Commit SHA]
  C --> D[Safe File Scan & Limits]
  D --> E[Language Detection & Read]
  E --> F[Code Chunking]
  F --> G[Indexable Docs & Validation]
  E --> H[Python AST Extraction]
  G --> I[Atomic DB Persistence]
  H --> I
```

## Processing Lifecycle & State Transitions

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> processing: Atomic conditional UPDATE (new attempt_id)
  processing --> completed: Analysis persisted + attempt_id & target match
  processing --> failed: Clone/scan/DB error
  failed --> processing: Retry (clears partial workspace)
  processing --> processing: Stale recovery (> stale timeout, new attempt_id)
```

`POST .../process` runs **synchronously** inside the HTTP request lifecycle; no background queue or worker broker is implemented yet.

## Engineering Highlights

- **Atomic analysis persistence**: Processor outputs are validated strictly against `AnalysisPayload` (matching target `url` and `branch`, non-negative counts, valid structure and file summaries) before `RepositoryAnalysis` and `status = "completed"` commit in the same transaction, conditioned on `processing_attempt_id`. Missing or malformed payloads fail the run (`500`) without writing completion state.
- **Attempt-specific workspace isolation**: Active runs clone into `<workspace>/<repository_id>/attempts/<attempt_id>`, preventing stale or superseded attempts from colliding with, overwriting, or deleting an active attempt's workspace.
- **TOCTOU-safe metadata updates & deletion**: `update_repository` and `delete_repository` use PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) plus conditional `status != 'processing'` predicates, and commit metadata changes and analysis invalidation in a single transaction.
- **No lost outputs or stale reads**: Changing `url` or `branch` resets the repository to `pending`, deletes stale analysis rows atomically, and clears the old workspace directory.
- **Defense-in-depth ingestion security**: Subprocess argument lists (`shell=False`), option terminator `--`, disabled hooks/symlinks/submodules/redirects, SSRF IP checks, symlink-safe workspace cleanup, sensitive-file exclusion, and error sanitization.
- **Fail-closed test database guard**: Destructive `drop_all()` test setup refuses to run if `TEST_DATABASE_URL` is missing, matches `DATABASE_URL`, or lacks a test database identifier.

## Technology Stack

- **API & Validation**: Python (`>=3.11,<3.14`), FastAPI, Pydantic v2, Uvicorn
- **Persistence & Migrations**: PostgreSQL 16, SQLAlchemy 2, `psycopg` v3, Alembic
- **Analysis & Ingestion**: Git CLI, Python `ast`, standard library (`ipaddress`, `socket`, `subprocess`)
- **Testing & Quality**: Pytest, HTTPX (`TestClient`), `pytest-cov`, Ruff
- **Containers & CI**: Docker, Docker Compose, GitHub Actions

## Database Design

```mermaid
erDiagram
  PROJECTS ||--o{ REPOSITORIES : contains
  REPOSITORIES ||--o| REPOSITORY_ANALYSES : stores

  PROJECTS {
    int id PK
    string name
    text description
    datetime created_at
  }

  REPOSITORIES {
    int id PK
    int project_id FK
    string name
    string url
    string branch
    string status
    datetime processed_at
    datetime processing_started_at
    string processing_attempt_id
    text processing_error
    datetime created_at
  }

  REPOSITORY_ANALYSES {
    int id PK
    int repository_id FK
    string schema_version
    string analyzed_url
    string analyzed_branch
    string commit_sha
    datetime analyzed_at
    int processing_duration_ms
    int file_count
    int skipped_file_count
    int function_count
    int class_count
    int import_count
    int chunk_count
    int indexable_document_count
    jsonb language_distribution
    jsonb structure
    jsonb file_summaries
  }
```

## API Documentation

Full endpoint reference, schemas, status codes, and curl examples are documented in [`docs/API.md`](docs/API.md). See also [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/SECURITY.md`](docs/SECURITY.md).

## Local Installation

### Prerequisites
- Python 3.11–3.13 (CI runs Python 3.12)
- PostgreSQL 16 (running locally or via Docker)
- Git

### Setup
```bash
git clone https://github.com/sindhanur-jagadeesh/ai-software-engineering-workspace.git
cd ai-software-engineering-workspace/backend

python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt
cp .env.example .env   # PowerShell: Copy-Item .env.example .env
# Edit .env with your local DATABASE_URL and TEST_DATABASE_URL

alembic upgrade head
uvicorn app.main:app --reload
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### Migration & Rollback Commands
```bash
alembic upgrade head                      # Apply all migrations
alembic downgrade 0001_initial_schema     # Roll back analysis & attempt columns
alembic stamp 0001_initial_schema         # Baseline a DB created before Alembic, then run upgrade head
```

## Docker Installation

Start PostgreSQL 16 and the FastAPI backend (migrations run automatically on container startup):

```bash
docker compose up --build
```

Useful commands:
```bash
docker compose logs -f api     # Inspect API logs
docker compose stop            # Stop services without deleting data
docker compose down            # Stop and remove containers (preserves volumes)
docker compose down -v         # Reset disposable local DB and workspace volumes
```

Default credentials in `compose.yaml` are strictly for local development and must not be reused in production.

## Example Repository Analysis Workflow

Run the deterministic self-contained demo using the bundled `demo_sample/` Python fixture (disposable SQLite DB and temp workspace):

```bash
python scripts/run_demo.py
```

The script demonstrates:
1. Creating a project (`POST /projects`)
2. Registering a repository (`POST /projects/{pid}/repositories`)
3. Triggering processing (`POST .../process`)
4. Reading status (`GET /projects/{pid}/repositories/{rid}`)
5. Retrieving persisted analysis (`GET .../analysis`)
6. Listing paginated file metadata (`GET .../analysis/files`)
7. Verifying duplicate processing returns `409 Conflict`

## Testing and Verified Results

```bash
cd backend
ruff check app
ruff format --check app
pytest --cov=app --cov-report=term-missing
```

### Verified Local Results (Python 3.13.7, disposable SQLite test DB)
- **Baseline (before upgrade):** 136 tests collected, 136 passed (134 inside sandbox + 2 MSYS2 `git clone` tests outside sandbox)
- **Final suite (local SQLite):** **191 collected, 189 passed, 0 failed, 2 skipped** (symlink creation skipped on unprivileged Windows; PostgreSQL row-locking concurrency test runs against PostgreSQL 16 in CI)
- **Measured coverage:** **92%** (`1178` statements, `96` missed)
  - Notable uncovered code: legacy deprecated `app/database_init.py` (0%), `app/database.py` `get_db()` generator lines (overridden in API tests), and rare OS/error branches in `config.py`, `file_scanner.py`, `repository_acquirer.py`, `repositories/analysis_repository.py`, and `repository_service.py`.
- **Ruff lint & format:** `All checks passed!`, `67 files already formatted`
- **Docker Compose syntax (`docker compose config --quiet`):** Valid (binds `127.0.0.1:8000:8000` loopback only)
- **Demo script (`scripts/run_demo.py`):** Passed end-to-end (6 files, 8 functions, 2 classes, 6 imports, duplicate `409 Conflict`)

PostgreSQL 16 execution, symlink protection, concurrent `process` vs `update`/`delete` locking tests, and Alembic `upgrade → downgrade → upgrade` are executed in GitHub Actions CI. Local `docker compose up --build` runtime verification remains pending because the Docker Desktop daemon was not running in this environment.

## CI Workflow

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on pushes and pull requests to `main` with least-privilege permissions (`contents: read`) and a PostgreSQL 16 service container:

```mermaid
flowchart LR
  A[Push / PR to main] --> B[Install Deps]
  B --> C[Ruff Lint & Format]
  C --> D[Alembic Up / Down / Up]
  D --> E[Pytest + Coverage vs Postgres 16]
  E --> F[FastAPI /health Smoke Test]
```

## Engineering Decisions and Trade-Offs

- **Alembic over ad hoc DDL**: Provides repeatable, reversible schema history and clean fresh/legacy upgrade paths.
- **Portable JSON/JSONB summaries**: Stores structured summaries natively as `JSONB` on PostgreSQL while letting fast unit tests run on SQLite when Docker/Postgres is unavailable.
- **Synchronous processing with DB locking**: Avoids premature Redis/Celery operational overhead while establishing the attempt-ID and stale-recovery model needed for a future async worker.
- **Public-host allowlist + SSRF checks**: Balances demonstration safety with configurable overrides (`REPOSITORY_ALLOWED_HOSTS`, `REPOSITORY_ALLOW_LOCAL_PATHS`).

## Security Considerations

See [`docs/SECURITY.md`](docs/SECURITY.md) for full details on URL/SSRF protections, hardened Git execution, symlink/sensitive-file skipping, resource limits, error sanitization, and test DB safety. **Do not expose this API publicly** until authentication, authorization, TLS, and rate limiting are added.

## Project Structure

```text
.
├── .github/workflows/ci.yml         # GitHub Actions CI pipeline
├── compose.yaml                     # Local PostgreSQL 16 + FastAPI Compose stack
├── demo_sample/                     # Original Python fixture repo for deterministic demo
├── scripts/run_demo.py              # End-to-end demo script
├── docs/
│   ├── API.md                       # Endpoint reference & examples
│   ├── ARCHITECTURE.md              # Architecture, pipeline & trade-offs
│   ├── SECURITY.md                  # Threat model & implemented controls
│   └── screenshots/                 # Real FastAPI Swagger UI screenshots
├── backend/
│   ├── alembic.ini
│   ├── alembic/                     # Versioned migrations (0001, 0002)
│   ├── Dockerfile                   # Non-root Python 3.12-slim container
│   ├── .dockerignore
│   ├── pyproject.toml               # Pytest, coverage & Ruff config
│   ├── requirements.txt             # Runtime dependencies
│   ├── requirements-dev.txt         # Dev, test & lint dependencies
│   ├── .env.example
│   └── app/
│       ├── api/                     # FastAPI router & Pydantic schemas
│       ├── models/                  # Project, Repository, RepositoryAnalysis
│       ├── repositories/            # SQLAlchemy data-access layer
│       ├── services/                # ProjectService, RepositoryService
│       ├── repository_processing/   # Acquirer, scanner, parser, chunker, processor
│       ├── indexing/                # CodeDocument & IndexableDocument builders
│       ├── agents/                  # Reserved placeholder for future roadmap
│       ├── tests/                   # 172 automated unit & integration tests
│       ├── config.py
│       ├── database.py
│       ├── database_init.py         # Deprecated legacy helper
│       └── main.py
└── README.md
```

## Known Limitations

- No authentication, authorization, tenant isolation, or rate limiting.
- Synchronous `POST .../process` execution blocks the request worker for the duration of clone and analysis.
- Python AST extraction covers only Python files; other languages receive metadata, language detection, and line-based chunking only.
- Raw file contents and chunk bodies are not persisted yet (only bounded metadata summaries).
- DNS resolution checks reduce SSRF risk but do not replace egress firewalls against DNS rebinding.
- Local Docker daemon was stopped during this audit; `docker compose config --quiet` validated the Compose file (bound to `127.0.0.1:8000:8000`), while live `docker compose up --build` runtime verification remains pending.

## Future Roadmap (Not Yet Implemented)

- React frontend workspace
- Embedding generation & `pgvector` integration
- Semantic code retrieval & Code RAG
- LangGraph agent orchestration
- AI debugging & autonomous code modification
- Sandboxed test execution & AI evaluation
- Authentication, multi-tenant authorization & cloud deployment

## License

No license file is currently included in this repository pending owner selection.
