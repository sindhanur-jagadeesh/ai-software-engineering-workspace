from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from app.models import Project, Repository, RepositoryAnalysis
from app.services import repository_service as rs_module
from app.services.repository_service import RepositoryService
from app.tests.test_database import validate_test_database_url


def _create_repo(db_session, *, branch="main", status=Repository.STATUS_PENDING, started_at=None):
    project = Project(name="Analysis Project", description="Desc")
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repo = Repository(
        project_id=project.id,
        name="Sample Repo",
        url="https://github.com/example/sample.git",
        branch=branch,
        status=status,
        processing_started_at=started_at,
    )
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    return project, repo


def _fake_analysis_processor(analysis_override=None, exception=None, side_effect=None):
    class FakeProcessor:
        def __init__(self, workspace_root, repository_id=None):
            self.workspace_root = workspace_root
            self.repository_id = repository_id

        def process_repository(self, repository_url, branch=None):
            if side_effect is not None:
                side_effect()
            if exception is not None:
                raise exception
            payload = analysis_override or {
                "schema_version": "1.0",
                "analyzed_url": repository_url,
                "analyzed_branch": branch or "main",
                "commit_sha": "b" * 40,
                "processing_duration_ms": 12,
                "file_count": 2,
                "skipped_file_count": 0,
                "function_count": 3,
                "class_count": 1,
                "import_count": 2,
                "chunk_count": 2,
                "indexable_document_count": 2,
                "language_distribution": {"Python": 2},
                "structure": {
                    "total_files": 2,
                    "languages": ["Python"],
                    "files_by_language": {"Python": ["a.py", "b.py"]},
                },
                "file_summaries": [
                    {
                        "relative_path": "a.py",
                        "language": "Python",
                        "size_bytes": 50,
                        "line_count": 5,
                        "chunk_count": 1,
                        "function_count": 2,
                        "class_count": 1,
                        "import_count": 1,
                        "functions": ["f1", "f2"],
                        "classes": ["C1"],
                        "imports": ["os"],
                        "parse_error": None,
                    },
                    {
                        "relative_path": "b.py",
                        "language": "Python",
                        "size_bytes": 30,
                        "line_count": 3,
                        "chunk_count": 1,
                        "function_count": 1,
                        "class_count": 0,
                        "import_count": 1,
                        "functions": ["g1"],
                        "classes": [],
                        "imports": ["sys"],
                        "parse_error": None,
                    },
                ],
            }
            return {
                "repository_path": self.workspace_root,
                "files": [],
                "structure": payload["structure"],
                "indexable_documents": [],
                "analysis": payload,
            }

    return FakeProcessor


def test_analysis_persisted_and_retrieved_via_api(client, db_session, monkeypatch):
    monkeypatch.setattr(rs_module, "RepositoryProcessor", _fake_analysis_processor())
    project, repo = _create_repo(db_session, branch="develop")

    # Pending repository cannot return analysis yet.
    pending_res = client.get(f"/projects/{project.id}/repositories/{repo.id}/analysis")
    assert pending_res.status_code == 409

    proc_res = client.post(f"/projects/{project.id}/repositories/{repo.id}/process")
    assert proc_res.status_code == 200
    assert proc_res.json()["status"] == "completed"

    res = client.get(f"/projects/{project.id}/repositories/{repo.id}/analysis")
    assert res.status_code == 200
    body = res.json()
    assert body["analyzed_branch"] == "develop"
    assert body["commit_sha"] == "b" * 40
    assert body["file_count"] == 2
    assert body["function_count"] == 3
    assert body["language_distribution"] == {"Python": 2}

    files_res = client.get(
        f"/projects/{project.id}/repositories/{repo.id}/analysis/files?offset=0&limit=1"
    )
    assert files_res.status_code == 200
    files_body = files_res.json()
    assert files_body["total"] == 2
    assert len(files_body["items"]) == 1
    assert files_body["items"][0]["relative_path"] == "a.py"


def test_analysis_endpoint_handles_failed_and_missing_states(client, db_session):
    project, repo = _create_repo(db_session, status=Repository.STATUS_FAILED)
    assert client.get(f"/projects/{project.id}/repositories/{repo.id}/analysis").status_code == 409

    repo.status = Repository.STATUS_COMPLETED
    db_session.commit()
    assert client.get(f"/projects/{project.id}/repositories/{repo.id}/analysis").status_code == 404


def test_db_persistence_failure_marks_repository_failed(client, db_session, monkeypatch):
    monkeypatch.setattr(rs_module, "RepositoryProcessor", _fake_analysis_processor())
    project, repo = _create_repo(db_session)

    service = RepositoryService()

    def boom(*args, **kwargs):
        raise RuntimeError("DB write exploded")

    monkeypatch.setattr(service.analysis_repository, "upsert", boom)

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(db_session, project.id, repo.id)

    assert exc_info.value.status_code == 500
    db_session.refresh(repo)
    assert repo.status == Repository.STATUS_FAILED
    assert db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).count() == 0


def test_stale_processing_recovery_succeeds(db_session, monkeypatch):
    monkeypatch.setattr(rs_module, "RepositoryProcessor", _fake_analysis_processor())
    stale_time = (datetime.now(UTC) - timedelta(hours=1)).replace(tzinfo=None)
    project, repo = _create_repo(
        db_session,
        status=Repository.STATUS_PROCESSING,
        started_at=stale_time,
    )

    service = RepositoryService()
    processed = service.process_repository(db_session, project.id, repo.id)
    assert processed.status == Repository.STATUS_COMPLETED


def test_superseded_attempt_cannot_overwrite_newer_attempt(db_session, monkeypatch):
    project, repo = _create_repo(db_session)

    def mutate_attempt():
        db_session.query(Repository).filter_by(id=repo.id).update(
            {"processing_attempt_id": "newer-attempt-id"}
        )
        db_session.commit()

    monkeypatch.setattr(
        rs_module,
        "RepositoryProcessor",
        _fake_analysis_processor(side_effect=mutate_attempt),
    )

    service = RepositoryService()
    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(db_session, project.id, repo.id)

    assert exc_info.value.status_code == 409
    db_session.refresh(repo)
    assert repo.status == Repository.STATUS_PROCESSING
    assert repo.processing_attempt_id == "newer-attempt-id"


def test_updating_branch_invalidates_previous_analysis_and_blocks_while_processing(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(rs_module, "RepositoryProcessor", _fake_analysis_processor())
    project, repo = _create_repo(db_session, branch="main")

    assert client.post(f"/projects/{project.id}/repositories/{repo.id}/process").status_code == 200
    assert db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).count() == 1

    upd = client.put(
        f"/projects/{project.id}/repositories/{repo.id}",
        json={"name": repo.name, "url": repo.url, "branch": "develop"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "pending"
    assert db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).count() == 0

    # Invalid branch rejected on update.
    bad_branch = client.put(
        f"/projects/{project.id}/repositories/{repo.id}",
        json={"name": repo.name, "url": repo.url, "branch": "--bad"},
    )
    assert bad_branch.status_code == 400

    # Block update/delete while processing.
    repo.status = Repository.STATUS_PROCESSING
    db_session.commit()
    assert (
        client.put(
            f"/projects/{project.id}/repositories/{repo.id}",
            json={"name": repo.name, "url": repo.url, "branch": "main"},
        ).status_code
        == 409
    )
    assert client.delete(f"/projects/{project.id}/repositories/{repo.id}").status_code == 409


@pytest.mark.parametrize(
    "test_url,app_url",
    [
        (None, "postgresql+psycopg://u:p@localhost:5432/ai_workspace"),
        ("", "postgresql+psycopg://u:p@localhost:5432/ai_workspace"),
        (
            "postgresql+psycopg://u:p@localhost:5432/ai_workspace_test",
            "postgresql+psycopg://u:p@localhost:5432/ai_workspace_test",
        ),
        (
            "postgresql+psycopg://u:p@localhost:5432/ai_workspace",
            "postgresql+psycopg://u:p@localhost:5432/other",
        ),
        ("sqlite:///production.db", None),
        ("mysql://u:p@localhost/test_db", None),
    ],
)
def test_validate_test_database_url_rejects_unsafe(test_url, app_url):
    with pytest.raises(RuntimeError):
        validate_test_database_url(test_url, app_url)


def test_validate_test_database_url_accepts_safe():
    assert validate_test_database_url("sqlite:///:memory:") == "sqlite:///:memory:"
    assert (
        validate_test_database_url(
            "postgresql+psycopg://u:p@localhost:5432/ai_workspace_test",
            "postgresql+psycopg://u:p@localhost:5432/ai_workspace",
        )
        == "postgresql+psycopg://u:p@localhost:5432/ai_workspace_test"
    )
