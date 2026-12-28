# API Reference

Base URL: `http://localhost:8000` (interactive Swagger UI at `/docs`, ReDoc at `/redoc`).

## Health & Diagnostics

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Root API status message (`200 OK`) |
| `GET` | `/health` | Health probe returning `{"status": "ok"}` (`200 OK`) |
| `GET` | `/api-test` | Service wiring diagnostic endpoint (`200 OK`) |

## Projects

| Method | Endpoint | Request Body | Response | Status Codes |
| --- | --- | --- | --- | --- |
| `POST` | `/projects` | `ProjectCreate` (`name`, optional `description`) | `ProjectResponse` | `200`, `422` |
| `GET` | `/projects` | — | `list[ProjectResponse]` | `200` |
| `GET` | `/projects/{project_id}` | — | `ProjectResponse` | `200`, `404` |
| `PUT` | `/projects/{project_id}` | `ProjectCreate` | `ProjectResponse` | `200`, `404`, `422` |
| `DELETE` | `/projects/{project_id}` | — | `ProjectResponse` | `200`, `404` |

### Example: Create Project
```bash
curl -X POST http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "TaskFlow Backend", "description": "Python service analysis"}'
```

## Repositories

All repository endpoints are scoped to `project_id`; accessing a repository through a different project ID returns `404 Not Found`.

| Method | Endpoint | Request Body | Response | Status Codes |
| --- | --- | --- | --- | --- |
| `POST` | `/projects/{project_id}/repositories` | `RepositoryCreate` (`name`, `url`, `branch="main"`) | `RepositoryResponse` | `200`, `404`, `422` |
| `GET` | `/projects/{project_id}/repositories` | — | `list[RepositoryResponse]` | `200` |
| `GET` | `/projects/{project_id}/repositories/{repository_id}` | — | `RepositoryResponse` | `200`, `404` |
| `PUT` | `/projects/{project_id}/repositories/{repository_id}` | `RepositoryCreate` | `RepositoryResponse` | `200`, `400`, `404`, `409` |
| `DELETE` | `/projects/{project_id}/repositories/{repository_id}` | — | `RepositoryResponse` | `200`, `404`, `409` |

> **Note:** Changing `url` or `branch` via `PUT` resets `status` to `pending`, deletes any stale persisted analysis, and removes the old workspace directory. `PUT` and `DELETE` return `409 Conflict` while a repository is in `processing` state.

### RepositoryResponse Schema
```json
{
  "id": 1,
  "project_id": 1,
  "name": "taskflow-demo",
  "url": "https://github.com/example/taskflow-demo.git",
  "branch": "main",
  "status": "completed",
  "processed_at": "2026-12-28T17:45:14.289559",
  "processing_error": null,
  "created_at": "2026-12-28T17:45:13.900120"
}
```

## Repository Processing Lifecycle

### `POST /projects/{project_id}/repositories/{repository_id}/process`
Runs the **synchronous** ingestion and static analysis pipeline, persists `RepositoryAnalysis`, and marks the repository `completed`.

State transitions:
- `pending` → `processing` → `completed`
- `processing` → `failed`
- `failed` → `processing` (clears stale partial workspace directory before retry)
- `processing` (stale beyond `REPOSITORY_PROCESSING_STALE_SECONDS`) → reclaimed with a new `processing_attempt_id`

| Status Code | Detail | Condition |
| --- | --- | --- |
| `200 OK` | `RepositoryResponse` (`status: "completed"`) | Processing and persistence succeeded |
| `400 Bad Request` | Validation error message | Disallowed URL scheme/host, private IP, local path disabled, invalid branch name, or invalid clone depth |
| `404 Not Found` | `"Repository not found"` | Repository does not exist in `project_id` |
| `409 Conflict` | `"Repository has already been processed."` | Already `completed` |
| `409 Conflict` | `"Repository is already being processed."` | Active non-stale `processing` run |
| `409 Conflict` | `"Repository clone already exists."` | Destination directory unexpectedly existed |
| `409 Conflict` | `"Processing attempt was superseded by a newer operation."` | Lock or URL/branch changed mid-run |
| `500 Internal Server Error` | `"Repository processing failed."` | Clone timeout/failure, unexpected error, or DB persistence failure |

## Analysis Results

### `GET /projects/{project_id}/repositories/{repository_id}/analysis`
Returns the persisted summary analysis for a completed repository.

| Status Code | Condition |
| --- | --- |
| `200 OK` | Analysis summary returned (`RepositoryAnalysisResponse`) |
| `404 Not Found` | Repository missing or analysis record unavailable |
| `409 Conflict` | Repository is `pending`, `processing`, or `failed` |

```json
{
  "id": 1,
  "repository_id": 1,
  "schema_version": "1.0",
  "analyzed_url": "https://github.com/example/taskflow-demo.git",
  "analyzed_branch": "main",
  "commit_sha": "4cfbfc63827daa071f8f80f27ecf4f2605790b6a",
  "analyzed_at": "2026-12-28T17:45:14.289559",
  "processing_duration_ms": 248,
  "file_count": 6,
  "skipped_file_count": 0,
  "function_count": 8,
  "class_count": 2,
  "import_count": 6,
  "chunk_count": 6,
  "indexable_document_count": 6,
  "language_distribution": {
    "Python": 5,
    "Unknown": 1
  },
  "structure": {
    "total_files": 6,
    "languages": ["Python", "Unknown"],
    "files_by_language": {
      "Unknown": ["README.md"],
      "Python": [
        "src/taskflow/__init__.py",
        "src/taskflow/models.py",
        "src/taskflow/service.py",
        "src/taskflow/utils.py",
        "tests/test_service.py"
      ]
    }
  }
}
```

### `GET /projects/{project_id}/repositories/{repository_id}/analysis/files`
Returns paginated per-file extracted metadata (no raw file contents).

Query parameters:
- `offset` (`int`, default `0`, `>= 0`)
- `limit` (`int`, default `50`, `1..200`)

Returns `RepositoryAnalysisFilesResponse` (`repository_id`, `total`, `offset`, `limit`, `items`). Same `404`/`409` status semantics as `GET .../analysis`.
