import os
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.models import Project, Repository, RepositoryAnalysis
from app.repository_processing.repository_acquirer import (
    RepositoryAcquirer,
    validate_attempt_id,
)
from app.repository_processing.repository_processor import RepositoryProcessor
from app.services import repository_service as rs_module
from app.services.repository_service import RepositoryService
from app.tests.test_database import TestSessionLocal, test_engine


def _init_real_git_repo(repo_dir):
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", "-b", "main", str(repo_dir)],
        check=True,
        capture_output=True,
    )
    (repo_dir / "service.py").write_text(
        "class Worker:\n    def run(self):\n        return 42\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo_dir), "add", "."], check=True, capture_output=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "-c",
            "user.name=Audit Test",
            "-c",
            "user.email=audit@example.com",
            "commit",
            "-m",
            "Initial commit",
        ],
        check=True,
        capture_output=True,
    )
    return subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _create_project_and_repo(db_session, url, *, branch="main", status=Repository.STATUS_PENDING):
    project = Project(name="Audit Project", description="Targeted audit")
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repo = Repository(
        project_id=project.id,
        name="audit-repo",
        url=url,
        branch=branch,
        status=status,
    )
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    return project, repo


def _valid_analysis(url, branch="main"):
    structure = {
        "total_files": 1,
        "languages": ["Python"],
        "files_by_language": {"Python": ["app.py"]},
    }
    return {
        "schema_version": "1.0",
        "analyzed_url": url,
        "analyzed_branch": branch,
        "commit_sha": "c" * 40,
        "processing_duration_ms": 5,
        "file_count": 1,
        "skipped_file_count": 0,
        "function_count": 1,
        "class_count": 0,
        "import_count": 0,
        "chunk_count": 1,
        "indexable_document_count": 1,
        "language_distribution": {"Python": 1},
        "structure": structure,
        "file_summaries": [
            {
                "relative_path": "app.py",
                "language": "Python",
                "size_bytes": 20,
                "line_count": 2,
                "chunk_count": 1,
                "function_count": 1,
                "class_count": 0,
                "import_count": 0,
                "functions": ["main"],
                "classes": [],
                "imports": [],
                "parse_error": None,
            }
        ],
    }


# ---------------------------------------------------------------------------
# Task 1: Attempt-specific workspace isolation & real filesystem recovery
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_id", ["", "../escape", "a/b", "a\\b", "-lead", "bad id", "x" * 65])
def test_validate_attempt_id_rejects_unsafe_values(bad_id):
    with pytest.raises(ValueError):
        validate_attempt_id(bad_id)


def test_stale_recovery_succeeds_with_real_leftover_workspace(tmp_path, db_session, monkeypatch):
    source_repo = tmp_path / "source"
    expected_sha = _init_real_git_repo(source_repo)
    workspace_root = tmp_path / "workspace"

    project, repo = _create_project_and_repo(
        db_session,
        url=str(source_repo),
        status=Repository.STATUS_PROCESSING,
    )
    stale_started = (datetime.now(UTC) - timedelta(hours=1)).replace(tzinfo=None)
    repo.processing_started_at = stale_started
    repo.processing_attempt_id = "stale-attempt-001"
    db_session.commit()

    # Simulate leftovers from both an older flat layout AND a crashed previous attempt.
    leftover_flat = workspace_root / str(repo.id) / "leftover.txt"
    leftover_flat.parent.mkdir(parents=True, exist_ok=True)
    leftover_flat.write_text("legacy leftover", encoding="utf-8")
    stale_attempt_dir = workspace_root / str(repo.id) / "attempts" / "stale-attempt-001"
    stale_attempt_dir.mkdir(parents=True, exist_ok=True)
    (stale_attempt_dir / "partial.txt").write_text("partial clone", encoding="utf-8")

    monkeypatch.setattr(rs_module, "REPOSITORY_WORKSPACE_ROOT", workspace_root)
    monkeypatch.setattr(
        rs_module,
        "RepositoryProcessor",
        lambda ws, repository_id=None, attempt_id=None: RepositoryProcessor(
            ws,
            repository_id=repository_id,
            attempt_id=attempt_id,
            allow_local_paths=True,
        ),
    )

    service = RepositoryService()
    processed = service.process_repository(db_session, project.id, repo.id)

    assert processed.status == Repository.STATUS_COMPLETED
    assert processed.processing_attempt_id != "stale-attempt-001"

    analysis = db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).one()
    assert analysis.commit_sha == expected_sha
    assert analysis.file_count == 1
    assert analysis.class_count == 1
    assert analysis.function_count == 1

    # Active winning attempt directory exists; old stale sibling attempt directory was pruned.
    winning_dir = workspace_root / str(repo.id) / "attempts" / processed.processing_attempt_id
    assert (winning_dir / "service.py").exists()
    assert not stale_attempt_dir.exists()


def test_superseded_attempt_cleans_only_its_own_directory(tmp_path, db_session, monkeypatch):
    workspace_root = tmp_path / "workspace"
    project, repo = _create_project_and_repo(
        db_session,
        url="https://github.com/example/repo.git",
    )

    active_attempt_dir = workspace_root / str(repo.id) / "attempts" / "active-attempt-id"
    active_attempt_dir.mkdir(parents=True, exist_ok=True)
    active_marker = active_attempt_dir / "keep.txt"
    active_marker.write_text("active attempt data", encoding="utf-8")

    monkeypatch.setattr(rs_module, "REPOSITORY_WORKSPACE_ROOT", workspace_root)
    captured_attempt_dir = {}

    class SupersedingProcessor:
        def __init__(self, ws, repository_id=None, attempt_id=None):
            self.ws = ws
            self.repository_id = repository_id
            self.attempt_id = attempt_id

        def process_repository(self, repository_url, branch="main"):
            own_dir = self.ws / str(self.repository_id) / "attempts" / self.attempt_id
            own_dir.mkdir(parents=True, exist_ok=True)
            (own_dir / "old.txt").write_text("old attempt", encoding="utf-8")
            captured_attempt_dir["path"] = own_dir

            # Simulate a newer attempt taking over before this one commits.
            db_session.query(Repository).filter_by(id=repo.id).update(
                {"processing_attempt_id": "active-attempt-id"}
            )
            db_session.commit()

            return {
                "repository_path": own_dir,
                "files": [],
                "structure": _valid_analysis(repository_url, branch)["structure"],
                "indexable_documents": [],
                "analysis": _valid_analysis(repository_url, branch),
            }

    monkeypatch.setattr(rs_module, "RepositoryProcessor", SupersedingProcessor)

    service = RepositoryService()
    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(db_session, project.id, repo.id)

    assert exc_info.value.status_code == 409
    assert not captured_attempt_dir["path"].exists()
    assert active_marker.exists()
    assert active_marker.read_text(encoding="utf-8") == "active attempt data"


def test_symlink_workspace_protection_refuses_escape(tmp_path):
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "do-not-delete.txt"
    sentinel.write_text("safe", encoding="utf-8")

    link_path = workspace_root / "99"
    try:
        os.symlink(outside, link_path, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("OS does not permit creating symlinks in this environment")

    acquirer = RepositoryAcquirer(workspace_root=workspace_root)
    with pytest.raises(ValueError, match="symlink"):
        acquirer.safe_remove_workspace_path(link_path)
    assert sentinel.exists()


# ---------------------------------------------------------------------------
# Task 2: Strict analysis validation before completion
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_result",
    [
        None,
        {},
        {"analysis": None},
        {"analysis": {"file_count": 1}},  # missing required fields
        {
            "analysis": {
                **_valid_analysis("https://github.com/example/repo.git", "main"),
                "file_count": -5,
            }
        },
        {
            "analysis": {
                **_valid_analysis("https://github.com/example/repo.git", "other-branch"),
            }
        },
        {
            "analysis": {
                **_valid_analysis("https://github.com/example/other.git", "main"),
            }
        },
    ],
)
def test_invalid_or_missing_analysis_prevents_completion(
    tmp_path, db_session, monkeypatch, bad_result
):
    workspace_root = tmp_path / "workspace"
    monkeypatch.setattr(rs_module, "REPOSITORY_WORKSPACE_ROOT", workspace_root)
    project, repo = _create_project_and_repo(db_session, url="https://github.com/example/repo.git")

    class BadProcessor:
        def __init__(self, ws, repository_id=None, attempt_id=None):
            pass

        def process_repository(self, repository_url, branch="main"):
            return bad_result

    monkeypatch.setattr(rs_module, "RepositoryProcessor", BadProcessor)

    service = RepositoryService()
    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(db_session, project.id, repo.id)

    assert exc_info.value.status_code == 500
    db_session.refresh(repo)
    assert repo.status == Repository.STATUS_FAILED
    assert repo.processed_at is None
    assert repo.processing_error is not None
    assert db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).count() == 0


# ---------------------------------------------------------------------------
# Task 3: Atomic invalidation & PostgreSQL concurrency tests
# ---------------------------------------------------------------------------


def test_update_failure_rolls_back_metadata_and_keeps_analysis(db_session, monkeypatch):
    project, repo = _create_project_and_repo(
        db_session,
        url="https://github.com/example/repo.git",
        status=Repository.STATUS_COMPLETED,
    )
    analysis = RepositoryAnalysis(
        repository_id=repo.id,
        **_valid_analysis(repo.url, repo.branch),
    )
    db_session.add(analysis)
    db_session.commit()

    # Force the analysis delete inside update_repository to fail and confirm rollback.
    original_execute = db_session.execute

    def failing_execute(statement, *args, **kwargs):
        sql_text = str(statement)
        if "DELETE FROM repository_analyses" in sql_text:
            raise RuntimeError("Simulated delete failure")
        return original_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db_session, "execute", failing_execute)

    service = RepositoryService()
    with pytest.raises(RuntimeError, match="Simulated delete failure"):
        service.update_repository(db_session, project.id, repo.id, repo.name, repo.url, "develop")

    db_session.rollback()
    fresh_repo = db_session.get(Repository, repo.id)
    assert fresh_repo.branch == "main"
    assert fresh_repo.status == Repository.STATUS_COMPLETED
    assert db_session.query(RepositoryAnalysis).filter_by(repository_id=repo.id).count() == 1


@pytest.mark.skipif(
    test_engine.dialect.name != "postgresql",
    reason="Row-level locking concurrency test requires PostgreSQL",
)
def test_postgresql_concurrent_process_vs_update_and_delete(tmp_path, db_session, monkeypatch):
    monkeypatch.setattr(rs_module, "REPOSITORY_WORKSPACE_ROOT", tmp_path / "workspace")
    project, repo = _create_project_and_repo(
        db_session,
        url="https://github.com/example/concurrent.git",
    )

    entered_processing = threading.Event()
    release_processing = threading.Event()

    class SlowProcessor:
        def __init__(self, ws, repository_id=None, attempt_id=None):
            pass

        def process_repository(self, repository_url, branch="main"):
            entered_processing.set()
            release_processing.wait(timeout=10)
            return {
                "repository_path": tmp_path,
                "files": [],
                "structure": _valid_analysis(repository_url, branch)["structure"],
                "indexable_documents": [],
                "analysis": _valid_analysis(repository_url, branch),
            }

    monkeypatch.setattr(rs_module, "RepositoryProcessor", SlowProcessor)

    process_errors = []

    def run_process():
        session = TestSessionLocal()
        try:
            RepositoryService().process_repository(session, project.id, repo.id)
        except Exception as exc:  # pragma: no cover - captured for assertion
            process_errors.append(exc)
        finally:
            session.close()

    worker = threading.Thread(target=run_process)
    worker.start()
    assert entered_processing.wait(timeout=5)

    # Concurrent update and delete must both fail with 409 while processing is active.
    update_session = TestSessionLocal()
    try:
        with pytest.raises(HTTPException) as upd_exc:
            RepositoryService().update_repository(
                update_session, project.id, repo.id, "renamed", repo.url, "develop"
            )
        assert upd_exc.value.status_code == 409
    finally:
        update_session.close()

    delete_session = TestSessionLocal()
    try:
        with pytest.raises(HTTPException) as del_exc:
            RepositoryService().delete_repository(delete_session, project.id, repo.id)
        assert del_exc.value.status_code == 409
    finally:
        delete_session.close()

    # Let processing finish and confirm DB remained consistent.
    time.sleep(0.05)
    release_processing.set()
    worker.join(timeout=10)

    assert not process_errors
    with test_engine.connect() as conn:
        row = (
            conn.execute(
                text("SELECT name, branch, status FROM repositories WHERE id = :id"),
                {"id": repo.id},
            )
            .mappings()
            .one()
        )
    assert row["name"] == "audit-repo"
    assert row["branch"] == "main"
    assert row["status"] == "completed"
