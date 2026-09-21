from fastapi import HTTPException

from sqlalchemy.orm import Session

from app.repositories.project_repository import ProjectRepository


class ProjectService:

    def __init__(self):
        self.project_repository = ProjectRepository()

    def get_test_message(self):
        return {
            "message": "Project service is working"
        }

    def create_project(
        self,
        db: Session,
        name: str,
        description: str | None = None
    ):
        return self.project_repository.create_project(
            db=db,
            name=name,
            description=description
        )

    def get_projects(self, db: Session):
        return self.project_repository.get_projects(db)

    def get_project_by_id(self, db: Session, project_id: int):
        project = self.project_repository.get_project_by_id(
            db=db,
            project_id=project_id
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return project

    def update_project(
        self,
        db: Session,
        project_id: int,
        name: str,
        description: str | None = None
    ):
        project = self.project_repository.update_project(
            db=db,
            project_id=project_id,
            name=name,
            description=description
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return project

    def delete_project(self, db: Session, project_id: int):
        project = self.project_repository.delete_project(
            db=db,
            project_id=project_id
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        return project