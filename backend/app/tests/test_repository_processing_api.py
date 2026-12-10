import pytest

from app.models import Project, Repository
from app.services import repository_service as repository_service_module
from app.tests.test_repository_processing_service import (
    _fake_processor_factory
)


def _create_repository_with_status(db_session, status=Repository.STATUS_PENDING):
    project = Project(
        name="Processing API Project",
        description="Project for processing API test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository = Repository(
        project_id=project.id,
        name="Processing API Repository",
        url="https://github.com/example/processing-api-repository.git",
        branch="main",
        status=status
    )

    db_session.add(repository)
    db_session.commit()
    db_session.refresh(repository)

    return project.id, repository


def test_process_repository_api_success(client, db_session, monkeypatch):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(None)
    )

    project_id, repository = _create_repository_with_status(db_session)

    response = client.post(
        f"/projects/{project_id}/repositories/{repository.id}/process"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "completed"
    assert body["processed_at"] is not None
    assert body["processing_error"] is None

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_COMPLETED


def test_process_repository_api_rejects_completed(
    client,
    db_session,
    monkeypatch
):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(None)
    )

    project_id, repository = _create_repository_with_status(
        db_session,
        status=Repository.STATUS_COMPLETED
    )

    response = client.post(
        f"/projects/{project_id}/repositories/{repository.id}/process"
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Repository has already been processed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_COMPLETED


def test_process_repository_api_rejects_processing(
    client,
    db_session,
    monkeypatch
):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(None)
    )

    project_id, repository = _create_repository_with_status(
        db_session,
        status=Repository.STATUS_PROCESSING
    )

    response = client.post(
        f"/projects/{project_id}/repositories/{repository.id}/process"
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Repository is already being processed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_PROCESSING


def test_process_repository_api_not_found(client, db_session, monkeypatch):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(None)
    )

    response = client.post(
        "/projects/999999/repositories/999999/process"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Repository not found"


def test_process_repository_api_raises_clone_exists(
    client,
    db_session,
    monkeypatch
):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(
            FileExistsError("Repository destination already exists")
        )
    )

    project_id, repository = _create_repository_with_status(db_session)

    response = client.post(
        f"/projects/{project_id}/repositories/{repository.id}/process"
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Repository clone already exists."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_FAILED
    assert repository.processing_error is not None


def test_process_repository_api_raises_internal_error(
    client,
    db_session,
    monkeypatch
):
    monkeypatch.setattr(
        repository_service_module,
        "RepositoryProcessor",
        _fake_processor_factory(RuntimeError("boom"))
    )

    project_id, repository = _create_repository_with_status(db_session)

    response = client.post(
        f"/projects/{project_id}/repositories/{repository.id}/process"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Repository processing failed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_FAILED
    assert repository.processing_error == "boom"
