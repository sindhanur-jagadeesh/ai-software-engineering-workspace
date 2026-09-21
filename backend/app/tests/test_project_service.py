import pytest

from fastapi import HTTPException

from app.services.project_service import ProjectService
def test_project_service_message():
    service = ProjectService()

    result = service.get_test_message()

    assert result == {
        "message": "Project service is working"
    }


def test_create_project_service(db_session):
    service = ProjectService()

    project = service.create_project(
        db=db_session,
        name="Service Test Project",
        description="Created through service"
    )

    assert project.id is not None
    assert project.name == "Service Test Project"
    assert project.description == "Created through service"


def test_get_projects_service(db_session):
    service = ProjectService()

    service.create_project(
        db=db_session,
        name="Service Project One",
        description="First service project"
    )

    service.create_project(
        db=db_session,
        name="Service Project Two",
        description="Second service project"
    )

    projects = service.get_projects(db_session)

    assert len(projects) == 2
    assert projects[0].name == "Service Project One"
    assert projects[1].name == "Service Project Two"


def test_get_project_by_id_service(db_session):
    service = ProjectService()

    created_project = service.create_project(
        db=db_session,
        name="Find Service Project",
        description="Project for service lookup"
    )

    project = service.get_project_by_id(
        db=db_session,
        project_id=created_project.id
    )

    assert project is not None
    assert project.id == created_project.id
    assert project.name == "Find Service Project"
    assert project.description == "Project for service lookup"


def test_get_project_by_id_service_not_found(db_session):
    service = ProjectService()

    with pytest.raises(HTTPException) as exc_info:
        service.get_project_by_id(
            db=db_session,
            project_id=999999
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Project not found"


def test_update_project_service(db_session):
    service = ProjectService()

    created_project = service.create_project(
        db=db_session,
        name="Original Service Project",
        description="Original description"
    )

    updated_project = service.update_project(
        db=db_session,
        project_id=created_project.id,
        name="Updated Service Project",
        description="Updated description"
    )

    assert updated_project is not None
    assert updated_project.id == created_project.id
    assert updated_project.name == "Updated Service Project"
    assert updated_project.description == "Updated description"

def test_delete_project_service(db_session):
    service = ProjectService()

    created_project = service.create_project(
        db=db_session,
        name="Delete Service Project",
        description="Project for service delete test"
    )

    deleted_project = service.delete_project(
        db=db_session,
        project_id=created_project.id
    )

    assert deleted_project is not None
    assert deleted_project.id == created_project.id
    assert deleted_project.name == "Delete Service Project"

    with pytest.raises(HTTPException) as exc_info:
        service.get_project_by_id(
            db=db_session,
            project_id=created_project.id
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Project not found"


def test_delete_project_service_not_found(db_session):
    service = ProjectService()

    with pytest.raises(HTTPException) as exc_info:
        service.delete_project(
            db=db_session,
            project_id=999999
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Project not found"