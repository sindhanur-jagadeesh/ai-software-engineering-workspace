import inspect
import logging
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.api.analysis_schema import AnalysisPayload
from app.config import (
    REPOSITORY_PROCESSING_STALE_SECONDS,
    REPOSITORY_WORKSPACE_ROOT,
)
from app.models import Repository, RepositoryAnalysis
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.repository_repository import RepositoryRepository
from app.repository_processing.repository_acquirer import (
    RepositoryAcquirer,
    sanitize_error_text,
    validate_attempt_id,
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
        candidate = root / str(repository_id)
        if candidate.is_symlink():
            raise ValueError("Refusing to remove symlink workspace path")
        target = candidate.resolve()
        if target == root or root not in target.parents:
            raise ValueError("Refusing to remove workspace path outside root")
        if target.exists():
            shutil.rmtree(target)

    def _safe_remove_attempt_workspace(self, repository_id: int, attempt_id: str) -> None:
        """Delete only this specific attempt's workspace directory."""
        validated_id = validate_attempt_id(attempt_id)
        acquirer = RepositoryAcquirer(REPOSITORY_WORKSPACE_ROOT)
        attempt_path = (
            Path(REPOSITORY_WORKSPACE_ROOT) / str(repository_id) / "attempts" / validated_id
        )
        if attempt_path.exists() and not attempt_path.is_symlink():
            acquirer.safe_remove_workspace_path(attempt_path)

    def _construct_processor(self, repository_id: int, attempt_id: str):
        target = (
            RepositoryProcessor.__init__
            if inspect.isclass(RepositoryProcessor)
            else RepositoryProcessor
        )
        params = inspect.signature(target).parameters
        kwargs = {"repository_id": repository_id}
        if "attempt_id" in params:
            kwargs["attempt_id"] = attempt_id
        return RepositoryProcessor(REPOSITORY_WORKSPACE_ROOT, **kwargs)

    def _invoke_processor(self, processor, repository_url: str, branch: str):
        process_fn = processor.process_repository
        params = inspect.signature(process_fn).parameters
        if "branch" in params:
            return process_fn(repository_url, branch=branch)
        return process_fn(repository_url)

    def _validate_analysis_payload(
        self,
        result: object,
        *,
        expected_url: str,
        expected_branch: str,
    ) -> dict:
        """Strictly validate processor output before allowing completion."""
        if not isinstance(result, dict):
            raise ValueError("Processor returned an invalid result (expected dict)")

        raw_analysis = result.get("analysis")
        if raw_analysis is None:
            raise ValueError("Processor result is missing required analysis payload")

        try:
            validated = AnalysisPayload.model_validate(raw_analysis)
        except ValidationError as exc:
            raise ValueError(
                f"Malformed analysis payload: {exc.error_count()} validation error(s)"
            ) from exc

        if validated.analyzed_url != expected_url:
            raise ValueError("Analysis URL does not match target repository URL")
        if validated.analyzed_branch != expected_branch:
            raise ValueError("Analysis branch does not match target repository branch")

        return validated.model_dump()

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

    def _lock_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ) -> Repository | None:
        """Lock the repository row on PostgreSQL to prevent TOCTOU races."""
        statement = (
            select(Repository)
            .where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
            )
            .with_for_update()
        )
        return db.execute(statement).scalar_one_or_none()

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
        try:
            validated_branch = validate_branch_name(branch)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        existing = self._lock_repository(db, project_id, repository_id)
        if existing is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Repository not found")

        if existing.status == Repository.STATUS_PROCESSING:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Cannot update repository while it is being processed.",
            )

        source_changed = existing.url != url or existing.branch != validated_branch

        values: dict = {
            "name": name,
            "url": url,
            "branch": validated_branch,
        }
        if source_changed:
            values.update(
                status=Repository.STATUS_PENDING,
                processed_at=None,
                processing_started_at=None,
                processing_attempt_id=None,
                processing_error=None,
            )

        # Conditional update guarantees an active processing transition cannot be
        # clobbered even on databases without SELECT ... FOR UPDATE (e.g. SQLite).
        updated = db.execute(
            update(Repository)
            .where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
                Repository.status != Repository.STATUS_PROCESSING,
            )
            .values(**values)
        )
        if updated.rowcount != 1:
            db.rollback()
            current = self.repository_repository.get_repository_by_id(db, project_id, repository_id)
            if current is None:
                raise HTTPException(status_code=404, detail="Repository not found")
            raise HTTPException(
                status_code=409,
                detail="Cannot update repository while it is being processed.",
            )

        if source_changed:
            db.execute(
                delete(RepositoryAnalysis).where(RepositoryAnalysis.repository_id == repository_id)
            )

        # Metadata update and analysis invalidation commit together atomically.
        db.commit()

        repository = self.repository_repository.get_repository_by_id(db, project_id, repository_id)
        if source_changed:
            try:
                self._safe_remove_repo_workspace(repository_id)
            except (OSError, ValueError):
                logger.warning("Failed to remove stale workspace for repository %s", repository_id)

        return repository

    def delete_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
    ):
        existing = self._lock_repository(db, project_id, repository_id)
        if existing is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Repository not found")

        if existing.status == Repository.STATUS_PROCESSING:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Cannot delete repository while it is being processed.",
            )

        # Snapshot fields for the response before deleting the row.
        snapshot = Repository(
            id=existing.id,
            project_id=existing.project_id,
            name=existing.name,
            url=existing.url,
            branch=existing.branch,
            status=existing.status,
            processed_at=existing.processed_at,
            processing_started_at=existing.processing_started_at,
            processing_attempt_id=existing.processing_attempt_id,
            processing_error=existing.processing_error,
            created_at=existing.created_at,
        )

        # Delete dependent analysis inside the same transaction (safe even if DB
        # cascade PRAGMAs are disabled) and guard against concurrent processing.
        db.execute(
            delete(RepositoryAnalysis).where(RepositoryAnalysis.repository_id == repository_id)
        )
        deleted = db.execute(
            delete(Repository).where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
                Repository.status != Repository.STATUS_PROCESSING,
            )
        )
        if deleted.rowcount != 1:
            db.rollback()
            current = self.repository_repository.get_repository_by_id(db, project_id, repository_id)
            if current is None:
                raise HTTPException(status_code=404, detail="Repository not found")
            raise HTTPException(
                status_code=409,
                detail="Cannot delete repository while it is being processed.",
            )

        db.commit()

        try:
            self._safe_remove_repo_workspace(repository_id)
        except (OSError, ValueError):
            logger.warning("Failed to remove workspace for deleted repository %s", repository_id)

        return snapshot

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

        try:
            processor = self._construct_processor(repository_id, attempt_id)
            result = self._invoke_processor(processor, target_url, target_branch)
        except FileExistsError as exc:
            self._safe_remove_attempt_workspace(repository_id, attempt_id)
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(
                status_code=409,
                detail="Repository clone already exists.",
            ) from exc
        except ValueError as exc:
            self._safe_remove_attempt_workspace(repository_id, attempt_id)
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Processing failed for repository %s", repository_id)
            self._safe_remove_attempt_workspace(repository_id, attempt_id)
            self._fail_attempt(db, project_id, repository_id, attempt_id, str(exc))
            raise HTTPException(
                status_code=500,
                detail="Repository processing failed.",
            ) from exc

        # Strictly require and validate analysis payload before marking completed.
        try:
            validated_analysis = self._validate_analysis_payload(
                result,
                expected_url=target_url,
                expected_branch=target_branch,
            )
        except ValueError as exc:
            logger.error("Invalid analysis payload for repository %s: %s", repository_id, exc)
            self._safe_remove_attempt_workspace(repository_id, attempt_id)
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
                # Superseded attempt cleans only its OWN attempt dir, never active dirs.
                self._safe_remove_attempt_workspace(repository_id, attempt_id)
                raise HTTPException(
                    status_code=409,
                    detail="Processing attempt was superseded by a newer operation.",
                )

            validated_analysis["analyzed_at"] = completed_at
            self.analysis_repository.upsert(
                db=db,
                repository_id=repository_id,
                payload=validated_analysis,
                commit=False,
            )

            db.commit()
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Failed to persist analysis for repository %s", repository_id)
            self._safe_remove_attempt_workspace(repository_id, attempt_id)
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

        # Now that this attempt owns the committed result, remove older sibling attempt dirs.
        try:
            RepositoryAcquirer(REPOSITORY_WORKSPACE_ROOT).cleanup_stale_attempts(
                repository_id, keep_attempt_id=attempt_id
            )
        except (OSError, ValueError):
            logger.warning("Could not prune stale attempt dirs for repository %s", repository_id)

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
