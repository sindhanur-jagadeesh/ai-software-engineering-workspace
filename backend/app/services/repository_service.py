import inspect
import logging
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.config import (
    REPOSITORY_PROCESSING_STALE_SECONDS,
    REPOSITORY_WORKSPACE_ROOT,
)
from app.models import Repository
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.repository_repository import RepositoryRepository
from app.repository_processing.repository_acquirer import (
    sanitize_error_text,
    validate_branch_name,
)
from app.repository_processing.repository_processor import RepositoryProcessor

logger = logging.getLogger(__name__)


def _naive_utc(dt: datetime) -> datetime:
    """Normalize datetimes for consistent comparison across PostgreSQL and SQLite."""
    if dt.tzinfo is not None:
        return dt.astimezone(UTC).replace(tzinfo=None)
    return dt


class RepositoryService:
    def __init__(self):
        self.project_repository = ProjectRepository()
        self.repository_repository = RepositoryRepository()
        self.analysis_repository = AnalysisRepository()

    def _safe_remove_repo_workspace(self, repository_id: int) -> None:
        root = Path(REPOSITORY_WORKSPACE_ROOT).resolve()
        target = (root / str(repository_id)).resolve()
        if target == root or root not in target.parents:
            raise ValueError("Refusing to remove workspace path outside root")
        if target.exists():
            shutil.rmtree(target)

    def _invoke_processor(self, processor, repository_url: str, branch: str):
        process_fn = processor.process_repository
        params = inspect.signature(process_fn).parameters
        if "branch" in params:
            return process_fn(repository_url, branch=branch)
        return process_fn(repository_url)

    def _fail_attempt(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
        attempt_id: str,
        error_message: str,
    ) -> None:
        safe_message = sanitize_error_text(error_message, REPOSITORY_WORKSPACE_ROOT)
        db.rollback()
        db.execute(
            update(Repository)
            .where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
                Repository.processing_attempt_id == attempt_id,
            )
            .values(
                status=Repository.STATUS_FAILED,
                processing_error=safe_message,
                processing_started_at=None,
            )
        )
        db.commit()

    def create_repository(
        self,
        db: Session,
        project_id: int,
        name: str,
        url: str,
        branch: str = "main",
    ):
        project = self.project_repository.get_project_by_id(
            db=db,
            project_id=project_id,
        )
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

        return self.repository_repository.create_repository(
            db=db,
            project_id=project_id,
            name=name,
            url=url,
            branch=branch,
        )

    def get_repositories(self, db: Session, project_id: int):
        return self.repository_repository.get_repositories(
            db=db,
            project_id=project_id,
        )

    def get_repository_by_id(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        repository = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )
        if repository is None:
            raise HTTPException(status_code=404, detail="Repository not found")
        return repository

    def update_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
        name: str,
        url: str,
        branch: str,
    ):
        existing = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )
        if existing is None:
            raise HTTPException(status_code=404, detail="Repository not found")

        if existing.status == Repository.STATUS_PROCESSING:
            raise HTTPException(
                status_code=409,
                detail="Cannot update repository while it is being processed.",
            )

        try:
            validated_branch = validate_branch_name(branch)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        source_changed = existing.url != url or existing.branch != validated_branch

        repository = self.repository_repository.update_repository(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
            name=name,
            url=url,
            branch=validated_branch,
        )

        # Invalidate previous analysis when source URL or branch changes so
        # stale analysis results are never served for the new target.
        if source_changed:
            self.analysis_repository.delete_by_repository_id(db, repository_id, commit=False)
            repository.status = Repository.STATUS_PENDING
            repository.processed_at = None
            repository.processing_started_at = None
            repository.processing_attempt_id = None
            repository.processing_error = None
            db.commit()
            db.refresh(repository)
            try:
                self._safe_remove_repo_workspace(repository_id)
            except OSError:
                logger.warning("Failed to remove stale workspace for repository %s", repository_id)

        return repository

    def delete_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        existing = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )
        if existing is None:
            raise HTTPException(status_code=404, detail="Repository not found")

        if existing.status == Repository.STATUS_PROCESSING:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete repository while it is being processed.",
            )

        repository = self.repository_repository.delete_repository(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )
        try:
            self._safe_remove_repo_workspace(repository_id)
        except OSError:
            logger.warning("Failed to remove workspace for deleted repository %s", repository_id)

        return repository

    def process_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        repository = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )
        if repository is None:
            raise HTTPException(status_code=404, detail="Repository not found")

        if repository.status == Repository.STATUS_COMPLETED:
            raise HTTPException(
                status_code=409,
                detail="Repository has already been processed.",
            )

        now = datetime.now(UTC)
        stale_cutoff = now - timedelta(seconds=REPOSITORY_PROCESSING_STALE_SECONDS)
        was_failed_retry = repository.status == Repository.STATUS_FAILED

        if repository.status == Repository.STATUS_PROCESSING:
            started_at = repository.processing_started_at
            is_stale = started_at is not None and _naive_utc(started_at) < _naive_utc(stale_cutoff)
            if not is_stale:
                raise HTTPException(
                    status_code=409,
                    detail="Repository is already being processed.",
                )

        attempt_id = uuid.uuid4().hex
        target_url = repository.url
        target_branch = repository.branch

        # Atomic conditional transition:
        # pending/failed -> processing, OR stale processing -> processing (new attempt_id).
        transition = db.execute(
            update(Repository)
            .where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
                or_(
                    Repository.status.in_([Repository.STATUS_PENDING, Repository.STATUS_FAILED]),
                    (
                        (Repository.status == Repository.STATUS_PROCESSING)
                        & Repository.processing_started_at.is_not(None)
                        & (Repository.processing_started_at < _naive_utc(stale_cutoff))
                    ),
                ),
            )
            .values(
                status=Repository.STATUS_PROCESSING,
                processing_started_at=_naive_utc(now),
                processing_attempt_id=attempt_id,
                processing_error=None,
            )
        )
        db.commit()

        if transition.rowcount != 1:
            db.refresh(repository)
            if repository.status == Repository.STATUS_COMPLETED:
                raise HTTPException(
                    status_code=409,
                    detail="Repository has already been processed.",
                )
            raise HTTPException(
                status_code=409,
                detail="Repository is already being processed.",
            )

        # When retrying a previously failed run, clear any partial workspace
        # directory safely so retries succeed cleanly.
        if was_failed_retry:
            try:
                self._safe_remove_repo_workspace(repository_id)
            except OSError:
                logger.warning("Could not clean partial workspace for repo %s", repository_id)

        try:
            processor = RepositoryProcessor(
                REPOSITORY_WORKSPACE_ROOT,
                repository_id=repository_id,
            )
            result = self._invoke_processor(processor, target_url, target_branch)
        except FileExistsError as exc:
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(
                status_code=409,
                detail="Repository clone already exists.",
            ) from exc
        except ValueError as exc:
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Processing failed for repository %s", repository_id)
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(
                status_code=500,
                detail="Repository processing failed.",
            ) from exc

        completed_at = _naive_utc(datetime.now(UTC))

        # Atomically persist analysis results and mark completion ONLY if this
        # attempt still owns the lock and URL/branch have not changed mid-run.
        try:
            claim = db.execute(
                update(Repository)
                .where(
                    Repository.id == repository_id,
                    Repository.project_id == project_id,
                    Repository.processing_attempt_id == attempt_id,
                    Repository.url == target_url,
                    Repository.branch == target_branch,
                )
                .values(
                    status=Repository.STATUS_COMPLETED,
                    processed_at=completed_at,
                    processing_started_at=None,
                    processing_error=None,
                )
            )
            if claim.rowcount != 1:
                db.rollback()
                raise HTTPException(
                    status_code=409,
                    detail="Processing attempt was superseded by a newer operation.",
                )

            analysis_data = result.get("analysis") if isinstance(result, dict) else None
            if analysis_data is not None:
                payload = dict(analysis_data)
                payload["analyzed_at"] = completed_at
                self.analysis_repository.upsert(
                    db=db,
                    repository_id=repository_id,
                    payload=payload,
                    commit=False,
                )

            db.commit()
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Failed to persist analysis for repository %s", repository_id)
            self._fail_attempt(
                db,
                project_id,
                repository_id,
                attempt_id,
                "Failed to persist repository analysis results.",
            )
            raise HTTPException(
                status_code=500,
                detail="Repository processing failed.",
            ) from exc

        db.refresh(repository)
        return repository

    def _require_completed_analysis(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        repository = self.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
        )

        if repository.status == Repository.STATUS_PENDING:
            raise HTTPException(
                status_code=409,
                detail="Repository has not been processed yet.",
            )
        if repository.status == Repository.STATUS_PROCESSING:
            raise HTTPException(
                status_code=409,
                detail="Repository is currently being processed.",
            )
        if repository.status == Repository.STATUS_FAILED:
            raise HTTPException(
                status_code=409,
                detail="Repository processing failed; analysis results are unavailable.",
            )

        analysis = self.analysis_repository.get_by_repository_id(
            db=db,
            repository_id=repository_id,
        )
        if analysis is None:
            raise HTTPException(
                status_code=404,
                detail="Analysis results not found.",
            )
        return analysis

    def get_repository_analysis(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        return self._require_completed_analysis(db, project_id, repository_id)

    def get_repository_analysis_files(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
        offset: int = 0,
        limit: int = 50,
    ):
        analysis = self._require_completed_analysis(db, project_id, repository_id)
        all_files = analysis.file_summaries or []
        return {
            "repository_id": repository_id,
            "total": len(all_files),
            "offset": offset,
            "limit": limit,
            "items": all_files[offset : offset + limit],
        }
