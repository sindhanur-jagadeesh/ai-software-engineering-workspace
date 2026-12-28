import pytest
from fastapi import HTTPException

from app.models import Project, Repository
from app.services import repository_service as repository_service_module
from app.services.repository_service import RepositoryService


def _fake_processor_factory(exception):
    class FakeProcessor:
        def __init__(self, workspace_root, repository_id=None, attempt_id=None):
            self.workspace_root = workspace_root
            self.repository_id = repository_id
            self.attempt_id = attempt_id
            self.exception = exception

        def process_repository(self, repository_url, branch="main"):
            if self.exception is not None:
                raise self.exception

            structure = {
                "total_files": 0,
                "languages": [],
                "files_by_language": {},
            }
            return {
                "repository_path": self.workspace_root,
                "files": [],
                "structure": structure,
                "indexable_documents": [],
                "analysis": {
                    "schema_version": "1.0",
                    "analyzed_url": repository_url,
                    "analyzed_branch": branch,
                    "commit_sha": None,
                    "processing_duration_ms": 0,
                    "file_count": 0,
                    "skipped_file_count": 0,
                    "function_count": 0,
                    "class_count": 0,
                    "import_count": 0,
                    "chunk_count": 0,
                    "indexable_document_count": 0,
                    "language_distribution": {},
                    "structure": structure,
                    "file_summaries": [],
                },
            }

    return FakeProcessor


@pytest.fixture
def fake_processor_cls(monkeypatch):
    def _install(exception=None):
        monkeypatch.setattr(
            repository_service_module, "RepositoryProcessor", _fake_processor_factory(exception)
        )

    return _install


def _create_repository_with_status(db_session, status=Repository.STATUS_PENDING):
    project = Project(
        name="Processing Service Project", description="Project for processing service test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository = Repository(
        project_id=project.id,
        name="Processing Service Repository",
        url="https://github.com/example/processing-service-repository.git",
        branch="main",
        status=status,
    )

    db_session.add(repository)
    db_session.commit()
    db_session.refresh(repository)

    return project.id, repository


def test_process_repository_service_success(db_session, fake_processor_cls):
    fake_processor_cls()

    project_id, repository = _create_repository_with_status(db_session)

    service = RepositoryService()

    processed = service.process_repository(
        db=db_session, project_id=project_id, repository_id=repository.id
    )

    assert processed.status == Repository.STATUS_COMPLETED
    assert processed.processed_at is not None
    assert processed.processing_error is None


def test_process_repository_service_raises_clone_exists(db_session, fake_processor_cls):
    fake_processor_cls(exception=FileExistsError("Repository destination already exists"))

    project_id, repository = _create_repository_with_status(db_session)

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Repository clone already exists."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_FAILED
    assert repository.processing_error is not None


def test_process_repository_service_raises_invalid_value(db_session, fake_processor_cls):
    fake_processor_cls(exception=ValueError("Invalid repository URL"))

    project_id, repository = _create_repository_with_status(db_session)

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid repository URL"

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_FAILED
    assert repository.processing_error == "Invalid repository URL"


def test_process_repository_service_raises_unexpected_error(db_session, fake_processor_cls):
    fake_processor_cls(exception=RuntimeError("boom"))

    project_id, repository = _create_repository_with_status(db_session)

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Repository processing failed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_FAILED
    assert repository.processing_error == "boom"


def test_process_repository_service_rejects_completed(db_session, fake_processor_cls):
    fake_processor_cls()

    project_id, repository = _create_repository_with_status(
        db_session, status=Repository.STATUS_COMPLETED
    )

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Repository has already been processed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_COMPLETED


def test_process_repository_service_rejects_processing(db_session, fake_processor_cls):
    fake_processor_cls()

    project_id, repository = _create_repository_with_status(
        db_session, status=Repository.STATUS_PROCESSING
    )

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Repository is already being processed."

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_PROCESSING


def test_process_repository_service_not_found(db_session, fake_processor_cls):
    fake_processor_cls()

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(db=db_session, project_id=999999, repository_id=999999)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"


def test_process_repository_service_wrong_project(db_session, fake_processor_cls):
    fake_processor_cls()

    project_1, repository = _create_repository_with_status(db_session)

    project_2 = Project(
        name="Processing Other Project", description="Other project for scoping test"
    )

    db_session.add(project_2)
    db_session.commit()
    db_session.refresh(project_2)

    service = RepositoryService()

    with pytest.raises(HTTPException) as exc_info:
        service.process_repository(
            db=db_session, project_id=project_2.id, repository_id=repository.id
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Repository not found"

    db_session.refresh(repository)
    assert repository.status == Repository.STATUS_PENDING
