from datetime import datetime, timezone

from fastapi import HTTPException

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import REPOSITORY_WORKSPACE_ROOT
from app.models import Repository
from app.repositories.project_repository import ProjectRepository
from app.repositories.repository_repository import RepositoryRepository
from app.repository_processing.repository_processor import RepositoryProcessor


class RepositoryService:

    def __init__(self):
        self.project_repository = ProjectRepository()
        self.repository_repository = RepositoryRepository()

    def create_repository(
        self,
        db: Session,
        project_id: int,
        name: str,
        url: str,
        branch: str = "main"
    ):
        project = self.project_repository.get_project_by_id(
            db=db,
            project_id=project_id
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return self.repository_repository.create_repository(
            db=db,
            project_id=project_id,
            name=name,
            url=url,
            branch=branch
        )

    def get_repositories(
        self,
        db: Session,
        project_id: int
    ):
        return self.repository_repository.get_repositories(
            db=db,
            project_id=project_id
        )

    def get_repository_by_id(
        self,
        db: Session,
        project_id: int,
        repository_id: int
    ):
        repository = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id
        )

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        return repository

    def update_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
        name: str,
        url: str,
        branch: str
    ):
        repository = self.repository_repository.update_repository(
            db=db,
            project_id=project_id,
            repository_id=repository_id,
            name=name,
            url=url,
            branch=branch
        )

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        return repository

    def delete_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int
    ):
        repository = self.repository_repository.delete_repository(
            db=db,
            project_id=project_id,
            repository_id=repository_id
        )

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        return repository

    def process_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int
    ):
        repository = self.repository_repository.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id
        )

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        if repository.status == Repository.STATUS_COMPLETED:
            raise HTTPException(
                status_code=409,
                detail="Repository has already been processed."
            )

        if repository.status == Repository.STATUS_PROCESSING:
            raise HTTPException(
                status_code=409,
                detail="Repository is already being processed."
            )

        # Atomic pending/failed -> processing transition. Only one
        # concurrent request can match this conditional UPDATE, so two
        # simultaneous requests can never both start processing.
        transition = db.execute(
            update(Repository)
            .where(
                Repository.id == repository_id,
                Repository.project_id == project_id,
                Repository.status.in_(
                    [
                        Repository.STATUS_PENDING,
                        Repository.STATUS_FAILED
                    ]
                )
            )
            .values(
                status=Repository.STATUS_PROCESSING,
                processing_error=None
            )
        )

        db.commit()

        if transition.rowcount != 1:
            db.refresh(repository)

            if repository.status == Repository.STATUS_COMPLETED:
                raise HTTPException(
                    status_code=409,
                    detail="Repository has already been processed."
                )

            raise HTTPException(
                status_code=409,
                detail="Repository is already being processed."
            )

        try:
            processor = RepositoryProcessor(
                REPOSITORY_WORKSPACE_ROOT,
                repository_id=repository_id
            )

            processor.process_repository(repository.url)
        except FileExistsError as exc:
            repository.status = Repository.STATUS_FAILED
            repository.processing_error = str(exc)

            db.commit()

            raise HTTPException(
                status_code=409,
                detail="Repository clone already exists."
            ) from exc
        except ValueError as exc:
            repository.status = Repository.STATUS_FAILED
            repository.processing_error = str(exc)

            db.commit()

            raise HTTPException(
                status_code=400,
                detail=str(exc)
            ) from exc
        except Exception as exc:
            repository.status = Repository.STATUS_FAILED
            repository.processing_error = str(exc)

            db.commit()

            raise HTTPException(
                status_code=500,
                detail="Repository processing failed."
            ) from exc

        repository.status = Repository.STATUS_COMPLETED
        repository.processed_at = datetime.now(timezone.utc)
        repository.processing_error = None

        db.commit()
        db.refresh(repository)

        return repository