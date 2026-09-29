from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Repository


class RepositoryRepository:

    def create_repository(
        self,
        db: Session,
        project_id: int,
        name: str,
        url: str,
        branch: str = "main"
    ):
        repository = Repository(
            project_id=project_id,
            name=name,
            url=url,
            branch=branch
        )

        db.add(repository)
        db.commit()
        db.refresh(repository)

        return repository

    def get_repositories(
        self,
        db: Session,
        project_id: int
    ):
        statement = select(Repository).where(
            Repository.project_id == project_id
        )

        result = db.execute(statement)

        return result.scalars().all()

    def get_repository_by_id(
        self,
        db: Session,
        project_id: int,
        repository_id: int
    ):
        statement = select(Repository).where(
            Repository.id == repository_id,
            Repository.project_id == project_id
        )

        result = db.execute(statement)

        return result.scalar_one_or_none()

    def update_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int,
        name: str,
        url: str,
        branch: str
    ):
        repository = self.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id
        )

        if repository is None:
            return None

        repository.name = name
        repository.url = url
        repository.branch = branch

        db.commit()
        db.refresh(repository)

        return repository

    def delete_repository(
        self,
        db: Session,
        project_id: int,
        repository_id: int
    ):
        repository = self.get_repository_by_id(
            db=db,
            project_id=project_id,
            repository_id=repository_id
        )

        if repository is None:
            return None

        db.delete(repository)
        db.commit()

        return repository