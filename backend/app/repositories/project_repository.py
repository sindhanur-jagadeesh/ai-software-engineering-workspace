from sqlalchemy import select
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

    def get_projects(self, db: Session):
        statement = select(Project)
        result = db.execute(statement)

        return result.scalars().all()

    def get_project_by_id(self, db: Session, project_id: int):
        statement = select(Project).where(Project.id == project_id)
        result = db.execute(statement)

        return result.scalar_one_or_none()
    
    def update_project(
        self,
        db: Session,
        project_id: int,
        name: str,
        description: str | None = None
    ):
        project = self.get_project_by_id(
            db=db,
            project_id=project_id
        )

        if project is None:
            return None

        project.name = name
        project.description = description

        db.commit()
        db.refresh(project)

        return project

    def delete_project(self, db: Session, project_id: int):
        project = self.get_project_by_id(
            db=db,
            project_id=project_id
        )

        if project is None:
            return None

        db.delete(project)
        db.commit()

        return project