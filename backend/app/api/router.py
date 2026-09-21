from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.project_schema import ProjectCreate, ProjectResponse
from app.database import get_db
from app.services.project_service import ProjectService


router = APIRouter()

project_service = ProjectService()


@router.get("/api-test")
def api_test():
    return project_service.get_test_message()


@router.post("/projects", response_model=ProjectResponse)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db)
):
    return project_service.create_project(
        db=db,
        name=project_data.name,
        description=project_data.description
    )


@router.get("/projects", response_model=list[ProjectResponse])
def get_projects(
    db: Session = Depends(get_db)
):
    return project_service.get_projects(db)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project_by_id(
    project_id: int,
    db: Session = Depends(get_db)
):
    return project_service.get_project_by_id(
        db=db,
        project_id=project_id
    )