from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.analysis_schema import (
    RepositoryAnalysisFilesResponse,
    RepositoryAnalysisResponse,
)
from app.api.project_schema import ProjectCreate, ProjectResponse
from app.api.repository_schema import RepositoryCreate, RepositoryResponse
from app.database import get_db
from app.services.project_service import ProjectService
from app.services.repository_service import RepositoryService

router = APIRouter()

project_service = ProjectService()
repository_service = RepositoryService()


@router.get("/api-test")
def api_test():
    return project_service.get_test_message()


# -------------------------
# Project API
# -------------------------


@router.post("/projects", response_model=ProjectResponse)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
):
    return project_service.create_project(
        db=db,
        name=project_data.name,
        description=project_data.description,
    )


@router.get("/projects", response_model=list[ProjectResponse])
def get_projects(db: Session = Depends(get_db)):
    return project_service.get_projects(db)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project_by_id(project_id: int, db: Session = Depends(get_db)):
    return project_service.get_project_by_id(db=db, project_id=project_id)


@router.put("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
):
    return project_service.update_project(
        db=db,
        project_id=project_id,
        name=project_data.name,
        description=project_data.description,
    )


@router.delete("/projects/{project_id}", response_model=ProjectResponse)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    return project_service.delete_project(db=db, project_id=project_id)


# -------------------------
# Repository API
# -------------------------


@router.post(
    "/projects/{project_id}/repositories",
    response_model=RepositoryResponse,
)
def create_repository(
    project_id: int,
    repository_data: RepositoryCreate,
    db: Session = Depends(get_db),
):
    return repository_service.create_repository(
        db=db,
        project_id=project_id,
        name=repository_data.name,
        url=repository_data.url,
        branch=repository_data.branch,
    )


@router.get(
    "/projects/{project_id}/repositories",
    response_model=list[RepositoryResponse],
)
def get_repositories(project_id: int, db: Session = Depends(get_db)):
    return repository_service.get_repositories(db=db, project_id=project_id)


@router.get(
    "/projects/{project_id}/repositories/{repository_id}",
    response_model=RepositoryResponse,
)
def get_repository_by_id(
    project_id: int,
    repository_id: int,
    db: Session = Depends(get_db),
):
    return repository_service.get_repository_by_id(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
    )


@router.put(
    "/projects/{project_id}/repositories/{repository_id}",
    response_model=RepositoryResponse,
)
def update_repository(
    project_id: int,
    repository_id: int,
    repository_data: RepositoryCreate,
    db: Session = Depends(get_db),
):
    return repository_service.update_repository(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
        name=repository_data.name,
        url=repository_data.url,
        branch=repository_data.branch,
    )


@router.delete(
    "/projects/{project_id}/repositories/{repository_id}",
    response_model=RepositoryResponse,
)
def delete_repository(
    project_id: int,
    repository_id: int,
    db: Session = Depends(get_db),
):
    return repository_service.delete_repository(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
    )


@router.post(
    "/projects/{project_id}/repositories/{repository_id}/process",
    response_model=RepositoryResponse,
)
def process_repository(
    project_id: int,
    repository_id: int,
    db: Session = Depends(get_db),
):
    return repository_service.process_repository(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
    )


@router.get(
    "/projects/{project_id}/repositories/{repository_id}/analysis",
    response_model=RepositoryAnalysisResponse,
)
def get_repository_analysis(
    project_id: int,
    repository_id: int,
    db: Session = Depends(get_db),
):
    return repository_service.get_repository_analysis(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
    )


@router.get(
    "/projects/{project_id}/repositories/{repository_id}/analysis/files",
    response_model=RepositoryAnalysisFilesResponse,
)
def get_repository_analysis_files(
    project_id: int,
    repository_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return repository_service.get_repository_analysis_files(
        db=db,
        project_id=project_id,
        repository_id=repository_id,
        offset=offset,
        limit=limit,
    )
