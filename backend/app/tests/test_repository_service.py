import pytest

from fastapi import HTTPException

from app.models import Project
from app.services.repository_service import RepositoryService


def test_create_repository_service(db_session):
    project = Project(
        name="Service Repository Project",
        description="Project for repository service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    service = RepositoryService()

    repository = service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Service Test Repository",
        url="https://github.com/example/service-test-repository.git",
        branch="main"
    )

    assert repository.id is not None
    assert repository.project_id == project.id
    assert repository.name == "Service Test Repository"
    assert repository.url == "https://github.com/example/service-test-repository.git"
    assert repository.branch == "main"


def test_create_repository_service_project_not_found(db_session):
    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.create_repository(
            db=db_session,
            project_id=999999,
            name="Invalid Project Repository",
            url="https://github.com/example/invalid-project.git",
            branch="main"
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Project not found"


def test_get_repositories_service(db_session):
    project = Project(
        name="Service Repository List Project",
        description="Project for repository list service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    service = RepositoryService()

    service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Service Repository One",
        url="https://github.com/example/service-repository-one.git",
        branch="main"
    )

    service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Service Repository Two",
        url="https://github.com/example/service-repository-two.git",
        branch="develop"
    )

    repositories = service.get_repositories(
        db=db_session,
        project_id=project.id
    )

    assert len(repositories) == 2
    assert repositories[0].name == "Service Repository One"
    assert repositories[1].name == "Service Repository Two"
    assert repositories[0].branch == "main"
    assert repositories[1].branch == "develop"


def test_get_repository_by_id_service(db_session):
    project = Project(
        name="Service Repository Lookup Project",
        description="Project for repository lookup service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Find Service Repository",
        url="https://github.com/example/find-service-repository.git",
        branch="main"
    )

    repository = service.get_repository_by_id(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id
    )

    assert repository is not None
    assert repository.id == created_repository.id
    assert repository.project_id == project.id
    assert repository.name == "Find Service Repository"
    assert repository.url == "https://github.com/example/find-service-repository.git"
    assert repository.branch == "main"


def test_get_repository_by_id_service_not_found(db_session):
    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.get_repository_by_id(
            db=db_session,
            project_id=999999,
            repository_id=999999
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_get_repository_by_id_service_wrong_project(db_session):
    project_1 = Project(
        name="Service Project One",
        description="Service Project One Description"
    )

    project_2 = Project(
        name="Service Project Two",
        description="Service Project Two Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Service Scoped Repository",
        url="https://github.com/example/service-scoped-repository.git",
        branch="main"
    )

    with pytest.raises(HTTPException) as exc_info:
        service.get_repository_by_id(
            db=db_session,
            project_id=project_2.id,
            repository_id=created_repository.id
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_update_repository_service(db_session):
    project = Project(
        name="Service Repository Update Project",
        description="Project for repository update service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Original Service Repository",
        url="https://github.com/example/original-service-repository.git",
        branch="main"
    )

    updated_repository = service.update_repository(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id,
        name="Updated Service Repository",
        url="https://github.com/example/updated-service-repository.git",
        branch="develop"
    )

    assert updated_repository is not None
    assert updated_repository.id == created_repository.id
    assert updated_repository.project_id == project.id
    assert updated_repository.name == "Updated Service Repository"
    assert updated_repository.url == "https://github.com/example/updated-service-repository.git"
    assert updated_repository.branch == "develop"


def test_update_repository_service_not_found(db_session):
    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.update_repository(
            db=db_session,
            project_id=999999,
            repository_id=999999,
            name="Does Not Exist",
            url="https://github.com/example/does-not-exist.git",
            branch="main"
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_update_repository_service_wrong_project(db_session):
    project_1 = Project(
        name="Service Update Project One",
        description="Service Update Project One Description"
    )

    project_2 = Project(
        name="Service Update Project Two",
        description="Service Update Project Two Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Original Service Repository",
        url="https://github.com/example/original-service.git",
        branch="main"
    )

    with pytest.raises(HTTPException) as exc_info:
        service.update_repository(
            db=db_session,
            project_id=project_2.id,
            repository_id=created_repository.id,
            name="Should Not Update",
            url="https://github.com/example/should-not-update.git",
            branch="develop"
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"

    unchanged_repository = service.get_repository_by_id(
        db=db_session,
        project_id=project_1.id,
        repository_id=created_repository.id
    )

    assert unchanged_repository.name == "Original Service Repository"
    assert unchanged_repository.url == "https://github.com/example/original-service.git"
    assert unchanged_repository.branch == "main"


def test_delete_repository_service(db_session):
    project = Project(
        name="Service Repository Delete Project",
        description="Project for repository delete service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project.id,
        name="Delete Service Repository",
        url="https://github.com/example/delete-service-repository.git",
        branch="main"
    )

    deleted_repository = service.delete_repository(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id
    )

    assert deleted_repository is not None
    assert deleted_repository.id == created_repository.id
    assert deleted_repository.name == "Delete Service Repository"

    with pytest.raises(HTTPException) as exc_info:
        service.get_repository_by_id(
            db=db_session,
            project_id=project.id,
            repository_id=created_repository.id
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_delete_repository_service_not_found(db_session):
    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.delete_repository(
            db=db_session,
            project_id=999999,
            repository_id=999999
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_delete_repository_service_wrong_project(db_session):
    project_1 = Project(
        name="Service Delete Project One",
        description="Service Delete Project One Description"
    )

    project_2 = Project(
        name="Service Delete Project Two",
        description="Service Delete Project Two Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    service = RepositoryService()

    created_repository = service.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Service Delete Repository",
        url="https://github.com/example/service-delete-repository.git",
        branch="main"
    )

    with pytest.raises(HTTPException) as exc_info:
        service.delete_repository(
            db=db_session,
            project_id=project_2.id,
            repository_id=created_repository.id
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"

    unchanged_repository = service.get_repository_by_id(
        db=db_session,
        project_id=project_1.id,
        repository_id=created_repository.id
    )

    assert unchanged_repository is not None
    assert unchanged_repository.id == created_repository.id