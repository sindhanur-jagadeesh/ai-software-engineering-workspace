# Architecture Overview

AI Software Engineering Workspace is structured as a layered FastAPI backend designed as the codebase ingestion and static analysis foundation for a future agentic software engineering workspace.

## Layered Design

| Layer | Location | Responsibility |
| --- | --- | --- |
| API | `backend/app/api/` | FastAPI routing, Pydantic request/response schemas, query parameter validation |
| Service | `backend/app/services/` | Business rules, processing lifecycle orchestration, concurrency guards, HTTP error mapping |
| Repository | `backend/app/repositories/` | SQLAlchemy data access (`ProjectRepository`, `RepositoryRepository`, `AnalysisRepository`) |
| Model | `backend/app/models/` | Relational ORM definitions (`Project`, `Repository`, `RepositoryAnalysis`) |
| Processing Pipeline | `backend/app/repository_processing/` | Safe Git cloning, scanning, language detection, Python AST parsing, chunking, structure extraction |
| Indexing Preparation | `backend/app/indexing/` | `CodeDocument` and validated `IndexableDocument` builders (ready for future embedding/RAG stages) |

## Database Models

- **`projects`**: Top-level logical workspace grouping repositories.
- **`repositories`**: Registered Git repository metadata, target `branch`, processing state (`status`), `processed_at`, `processing_started_at`, `processing_attempt_id`, and sanitized `processing_error`.
- **`repository_analyses`**: One-to-one persisted analysis snapshot per repository (`repository_id` unique FK with `ON DELETE CASCADE`).

### Relational vs. JSONB Storage Rationale
Scalar metrics used for filtering, auditing, and integrity checks (`file_count`, `skipped_file_count`, `function_count`, `class_count`, `import_count`, `chunk_count`, `indexable_document_count`, `commit_sha`, `analyzed_branch`, `processing_duration_ms`, `schema_version`) are stored as typed relational columns.

Nested, bounded summary payloads (`language_distribution`, `structure`, `file_summaries`) use `JSON().with_variant(JSONB(), "postgresql")`: native `JSONB` on PostgreSQL for compact storage and future indexing/querying, while remaining portable to SQLite in lightweight unit tests. Raw full file contents and secrets are intentionally **not** persisted.

## Processing Pipeline

1. **Acquire (`RepositoryAcquirer`)**: Validates URL/branch/host/SSRF rules and `attempt_id`, clones into an isolated attempt workspace (`<workspace_root>/<repository_id>/attempts/<attempt_id>`) with shallow depth and hardened Git flags, and resolves `HEAD` commit SHA.
2. **Scan (`FileScanner`)**: Walks the repository excluding build/dependency/cache directories, symlinks, sensitive filenames, and files exceeding size/count/total-byte limits.
3. **Read & Detect (`FileContentReader`, `LanguageDetector`)**: Skips binary/non-UTF-8 files gracefully and maps file extensions to language names.
4. **Chunk & Prepare Documents (`CodeChunker`, `CodeDocumentBuilder`, `IndexableDocumentBuilder`)**: Splits content into line-bounded chunks, builds `CodeDocument` and `IndexableDocument` records, and validates unique document IDs (`IndexableDocumentCollectionValidator`).
5. **Parse Python AST (`CodeParser`, `CodeStructureExtractor`)**: Extracts functions (sync/async), classes, and imports. `SyntaxError` is captured per-file as `parse_error` without aborting the entire repository.
6. **Validate & Persist Atomically (`RepositoryService`)**: Strictly validates the processor output via `AnalysisPayload` (matching target `url` and `branch`), then persists `RepositoryAnalysis` and flips `Repository.status = 'completed'` in the same database transaction conditioned on `processing_attempt_id`, `url`, and `branch`. Only after commit are stale sibling attempt directories pruned.

## Concurrency & Failure Handling

- **Atomic state transition**: `UPDATE repositories SET status = 'processing', processing_attempt_id = :id, processing_started_at = :now WHERE id = :repo_id AND (status IN ('pending', 'failed') OR (status = 'processing' AND processing_started_at < :stale_cutoff))`.
- **Stale recovery**: Interrupted `processing` runs older than `REPOSITORY_PROCESSING_STALE_SECONDS` (default `600s`) can be reclaimed by a new attempt.
- **Supersession protection**: Final completion/failure writes verify `processing_attempt_id`, preventing a delayed older attempt from overwriting a newer attempt's state or analysis results.
- **Metadata invalidation & TOCTOU protection**: `update_repository` and `delete_repository` acquire a PostgreSQL row-level lock (`SELECT ... FOR UPDATE`) and execute conditional `status != 'processing'` statements. Updating `url` or `branch` resets `status` to `pending` and deletes stale analysis results in the **same transaction**. Updates and deletes are blocked (`409`) while `processing`.
- **Synchronous execution**: `POST .../process` executes synchronously inside the HTTP request lifecycle; no external queue (Redis/Celery) is introduced at this stage.

## Trade-Offs & Future Scalability

- **Synchronous API vs. task queue**: Keeps deployment and local reproduction simple for a portfolio backend while remaining easy to move behind a background worker later because lifecycle tracking and attempt IDs already live in PostgreSQL.
- **Bounded JSONB summaries vs. normalized file/symbol tables**: Avoids heavy write amplification for moderate repositories; if symbol-level SQL search or cross-repo queries are needed later, `file_summaries` can be normalized into child tables using `schema_version` migrations.
- **Static local analysis without code execution**: Eliminates arbitrary code execution risk from untrusted repositories while leaving room for a future sandboxed container runner.
