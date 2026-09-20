from sqlalchemy.orm import Session

from app.repositories.project_repository import ProjectRepository


class ProjectService:

    def __init__(self):
        self.project_repository = ProjectRepository()

    def get_test_message(self):
        return self.project_repository.get_test_message()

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