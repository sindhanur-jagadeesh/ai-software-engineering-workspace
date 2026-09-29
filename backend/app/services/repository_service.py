from fastapi import HTTPException

from sqlalchemy.orm import Session

from app.repositories.project_repository import ProjectRepository
from app.repositories.repository_repository import RepositoryRepository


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