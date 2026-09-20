from sqlalchemy.orm import Session

from app.models import Project


class ProjectRepository:

    def get_test_message(self):
        return {
            "message": "Project repository is working"
        }

    def create_project(
        self,
        db: Session,
        name: str,
        description: str | None = None
    ):
        project = Project(
            name=name,
            description=description
        )

        db.add(project)
        db.commit()
        db.refresh(project)

        return project