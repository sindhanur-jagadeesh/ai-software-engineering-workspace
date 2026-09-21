from app.repositories.project_repository import ProjectRepository


def test_project_repository_message():
    repository = ProjectRepository()

    result = repository.get_test_message()

    assert result == {
        "message": "Project repository is working"
    }


def test_create_project(db_session):
    repository = ProjectRepository()

    project = repository.create_project(
        db=db_session,
        name="Test Project",
        description="Created by automated test"
    )

    assert project.id is not None
    assert project.name == "Test Project"
    assert project.description == "Created by automated test"


def test_get_projects(db_session):
    repository = ProjectRepository()

    repository.create_project(
        db=db_session,
        name="Project One",
        description="First test project"
    )

    repository.create_project(
        db=db_session,
        name="Project Two",
        description="Second test project"
    )

    projects = repository.get_projects(db_session)

    assert len(projects) == 2
    assert projects[0].name == "Project One"
    assert projects[1].name == "Project Two"


def test_get_project_by_id(db_session):
    repository = ProjectRepository()

    created_project = repository.create_project(
        db=db_session,
        name="Find Me",
        description="Project for ID lookup"
    )

    project = repository.get_project_by_id(
        db=db_session,
        project_id=created_project.id
    )

    assert project is not None
    assert project.id == created_project.id
    assert project.name == "Find Me"
    assert project.description == "Project for ID lookup"


def test_update_project(db_session):
    repository = ProjectRepository()

    created_project = repository.create_project(
        db=db_session,
        name="Original Project",
        description="Original description"
    )

    updated_project = repository.update_project(
        db=db_session,
        project_id=created_project.id,
        name="Updated Project",
        description="Updated description"
    )

    assert updated_project is not None
    assert updated_project.id == created_project.id
    assert updated_project.name == "Updated Project"
    assert updated_project.description == "Updated description"



def test_delete_project(db_session):
    repository = ProjectRepository()

    created_project = repository.create_project(
        db=db_session,
        name="Delete Me",
        description="Project for delete test"
    )

    deleted_project = repository.delete_project(
        db=db_session,
        project_id=created_project.id
    )

    assert deleted_project is not None
    assert deleted_project.id == created_project.id
    assert deleted_project.name == "Delete Me"

    remaining_project = repository.get_project_by_id(
        db=db_session,
        project_id=created_project.id
    )

    assert remaining_project is None