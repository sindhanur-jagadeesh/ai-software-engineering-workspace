from app.repositories.repository_repository import RepositoryRepository
from app.models import Project


def test_create_repository(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository = RepositoryRepository().create_repository(
        db=db_session,
        project_id=project.id,
        name="Test Repository",
        url="https://github.com/test/repository.git",
        branch="main"
    )

    assert repository.id is not None
    assert repository.project_id == project.id
    assert repository.name == "Test Repository"
    assert repository.url == "https://github.com/test/repository.git"
    assert repository.branch == "main"


def test_get_repositories(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository_repository = RepositoryRepository()

    repository_repository.create_repository(
        db=db_session,
        project_id=project.id,
        name="Repository 1",
        url="https://github.com/test/repository1.git",
        branch="main"
    )

    repository_repository.create_repository(
        db=db_session,
        project_id=project.id,
        name="Repository 2",
        url="https://github.com/test/repository2.git",
        branch="develop"
    )

    repositories = repository_repository.get_repositories(
        db=db_session,
        project_id=project.id
    )

    assert len(repositories) == 2
    assert repositories[0].project_id == project.id
    assert repositories[1].project_id == project.id


def test_get_repository_by_id(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project.id,
        name="Test Repository",
        url="https://github.com/test/repository.git",
        branch="main"
    )

    repository = repository_repository.get_repository_by_id(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id
    )

    assert repository is not None
    assert repository.id == created_repository.id
    assert repository.project_id == project.id


def test_get_repository_by_id_wrong_project(db_session):
    project_1 = Project(
        name="Project 1",
        description="Project 1 Description"
    )

    project_2 = Project(
        name="Project 2",
        description="Project 2 Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Test Repository",
        url="https://github.com/test/repository.git",
        branch="main"
    )

    repository = repository_repository.get_repository_by_id(
        db=db_session,
        project_id=project_2.id,
        repository_id=created_repository.id
    )

    assert repository is None


def test_update_repository(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project.id,
        name="Old Repository",
        url="https://github.com/test/old.git",
        branch="main"
    )

    updated_repository = repository_repository.update_repository(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id,
        name="Updated Repository",
        url="https://github.com/test/updated.git",
        branch="develop"
    )

    assert updated_repository is not None
    assert updated_repository.id == created_repository.id
    assert updated_repository.project_id == project.id
    assert updated_repository.name == "Updated Repository"
    assert updated_repository.url == "https://github.com/test/updated.git"
    assert updated_repository.branch == "develop"


def test_update_repository_not_found(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository = RepositoryRepository().update_repository(
        db=db_session,
        project_id=project.id,
        repository_id=999999,
        name="Updated Repository",
        url="https://github.com/test/updated.git",
        branch="develop"
    )

    assert repository is None


def test_update_repository_wrong_project(db_session):
    project_1 = Project(
        name="Project 1",
        description="Project 1 Description"
    )

    project_2 = Project(
        name="Project 2",
        description="Project 2 Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Original Repository",
        url="https://github.com/test/original.git",
        branch="main"
    )

    repository = repository_repository.update_repository(
        db=db_session,
        project_id=project_2.id,
        repository_id=created_repository.id,
        name="Should Not Update",
        url="https://github.com/test/should-not-update.git",
        branch="develop"
    )

    assert repository is None

    unchanged_repository = repository_repository.get_repository_by_id(
        db=db_session,
        project_id=project_1.id,
        repository_id=created_repository.id
    )

    assert unchanged_repository is not None
    assert unchanged_repository.name == "Original Repository"
    assert unchanged_repository.url == "https://github.com/test/original.git"
    assert unchanged_repository.branch == "main"


def test_delete_repository(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project.id,
        name="Test Repository",
        url="https://github.com/test/repository.git",
        branch="main"
    )

    deleted_repository = repository_repository.delete_repository(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id
    )

    assert deleted_repository is not None
    assert deleted_repository.id == created_repository.id

    repository = repository_repository.get_repository_by_id(
        db=db_session,
        project_id=project.id,
        repository_id=created_repository.id
    )

    assert repository is None


def test_delete_repository_not_found(db_session):
    project = Project(
        name="Test Project",
        description="Test Description"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repository = RepositoryRepository().delete_repository(
        db=db_session,
        project_id=project.id,
        repository_id=999999
    )

    assert repository is None


def test_delete_repository_wrong_project(db_session):
    project_1 = Project(
        name="Project 1",
        description="Project 1 Description"
    )

    project_2 = Project(
        name="Project 2",
        description="Project 2 Description"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    repository_repository = RepositoryRepository()

    created_repository = repository_repository.create_repository(
        db=db_session,
        project_id=project_1.id,
        name="Test Repository",
        url="https://github.com/test/repository.git",
        branch="main"
    )

    repository = repository_repository.delete_repository(
        db=db_session,
        project_id=project_2.id,
        repository_id=created_repository.id
    )

    assert repository is None

    unchanged_repository = repository_repository.get_repository_by_id(
        db=db_session,
        project_id=project_1.id,
        repository_id=created_repository.id
    )

    assert unchanged_repository is not None
    assert unchanged_repository.id == created_repository.id