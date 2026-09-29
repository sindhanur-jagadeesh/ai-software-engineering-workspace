from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "AI Software Engineering Workspace API is running"
    }


def test_create_project(client):
    response = client.post(
        "/projects",
        json={
            "name": "API Test Project",
            "description": "Created through API test"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] is not None
    assert data["name"] == "API Test Project"
    assert data["description"] == "Created through API test"
    assert data["created_at"] is not None


def test_get_projects(client):
    client.post(
        "/projects",
        json={
            "name": "Project One",
            "description": "First API project"
        }
    )

    client.post(
        "/projects",
        json={
            "name": "Project Two",
            "description": "Second API project"
        }
    )

    response = client.get("/projects")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["name"] == "Project One"
    assert data[1]["name"] == "Project Two"


def test_get_project_by_id(client):
    create_response = client.post(
        "/projects",
        json={
            "name": "Find This Project",
            "description": "Project for ID lookup"
        }
    )

    assert create_response.status_code == 200

    project_id = create_response.json()["id"]

    response = client.get(f"/projects/{project_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == project_id
    assert data["name"] == "Find This Project"
    assert data["description"] == "Project for ID lookup"


def test_get_project_by_id_not_found(client):
    response = client.get("/projects/999999")

    assert response.status_code == 404

    data = response.json()

    assert data["detail"] == "Project not found"


def test_update_project(client):
    create_response = client.post(
        "/projects",
        json={
            "name": "Original Project",
            "description": "Original description"
        }
    )

    assert create_response.status_code == 200

    project_id = create_response.json()["id"]

    response = client.put(
        f"/projects/{project_id}",
        json={
            "name": "Updated Project",
            "description": "Updated description"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == project_id
    assert data["name"] == "Updated Project"
    assert data["description"] == "Updated description"


def test_update_project_not_found(client):
    response = client.put(
        "/projects/999999",
        json={
            "name": "Does Not Exist",
            "description": "This project should not exist"
        }
    )

    assert response.status_code == 404

    data = response.json()

    assert data["detail"] == "Project not found"


def test_delete_project(client):
    create_response = client.post(
        "/projects",
        json={
            "name": "Delete This Project",
            "description": "Project for API delete test"
        }
    )

    assert create_response.status_code == 200

    project_id = create_response.json()["id"]

    response = client.delete(f"/projects/{project_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == project_id
    assert data["name"] == "Delete This Project"
    assert data["description"] == "Project for API delete test"


def test_delete_project_not_found(client):
    response = client.delete("/projects/999999")

    assert response.status_code == 404

    data = response.json()

    assert data["detail"] == "Project not found"


def test_create_repository_api(client, db_session):
    from app.models import Project

    project = Project(
        name="API Repository Project",
        description="Project for repository API test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    response = client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Test Repository",
            "url": "https://github.com/example/test-repository.git",
            "branch": "main"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] is not None
    assert data["project_id"] == project.id
    assert data["name"] == "Test Repository"
    assert data["url"] == "https://github.com/example/test-repository.git"
    assert data["branch"] == "main"
    assert "created_at" in data


def test_create_repository_api_project_not_found(client):
    response = client.post(
        "/projects/999999/repositories",
        json={
            "name": "Invalid Project Repository",
            "url": "https://github.com/example/invalid-project.git",
            "branch": "main"
        }
    )

    assert response.status_code == 404

    data = response.json()

    assert data["detail"] == "Project not found"

def test_get_repositories_api(client, db_session):
    from app.models import Project

    project = Project(
        name="API Get Repositories Project",
        description="Project for getting repositories"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Repository One",
            "url": "https://github.com/example/repository-one.git",
            "branch": "main"
        }
    )

    client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Repository Two",
            "url": "https://github.com/example/repository-two.git",
            "branch": "develop"
        }
    )

    response = client.get(
        f"/projects/{project.id}/repositories"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["name"] == "Repository One"
    assert data[0]["url"] == "https://github.com/example/repository-one.git"
    assert data[0]["branch"] == "main"

    assert data[1]["name"] == "Repository Two"
    assert data[1]["url"] == "https://github.com/example/repository-two.git"
    assert data[1]["branch"] == "develop"

    assert data[0]["project_id"] == project.id
    assert data[1]["project_id"] == project.id


def test_get_repository_by_id_api(client, db_session):
    from app.models import Project

    project = Project(
        name="API Repository ID Project",
        description="Project for repository ID test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    create_response = client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Find This Repository",
            "url": "https://github.com/example/find-this.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    created_repository = create_response.json()

    response = client.get(
        f"/projects/{project.id}/repositories/"
        f"{created_repository['id']}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == created_repository["id"]
    assert data["project_id"] == project.id
    assert data["name"] == "Find This Repository"
    assert data["url"] == "https://github.com/example/find-this.git"
    assert data["branch"] == "main"


def test_get_repository_by_id_wrong_project_api(client, db_session):
    from app.models import Project

    project_1 = Project(
        name="API Wrong Project One",
        description="First project for wrong-project test"
    )

    project_2 = Project(
        name="API Wrong Project Two",
        description="Second project for wrong-project test"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    create_response = client.post(
        f"/projects/{project_1.id}/repositories",
        json={
            "name": "Scoped Repository",
            "url": "https://github.com/example/scoped-repository.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    repository_id = create_response.json()["id"]

    response = client.get(
        f"/projects/{project_2.id}/repositories/{repository_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Repository not found"


def test_update_repository_api(client, db_session):
    from app.models import Project

    project = Project(
        name="API Update Repository Project",
        description="Project for repository update test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    create_response = client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Original Repository",
            "url": "https://github.com/example/original.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    repository = create_response.json()

    response = client.put(
        f"/projects/{project.id}/repositories/{repository['id']}",
        json={
            "name": "Updated Repository",
            "url": "https://github.com/example/updated.git",
            "branch": "develop"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == repository["id"]
    assert data["project_id"] == project.id
    assert data["name"] == "Updated Repository"
    assert data["url"] == "https://github.com/example/updated.git"
    assert data["branch"] == "develop"


def test_update_repository_wrong_project_api(client, db_session):
    from app.models import Project

    project_1 = Project(
        name="API Update Wrong Project One",
        description="First update project"
    )

    project_2 = Project(
        name="API Update Wrong Project Two",
        description="Second update project"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    create_response = client.post(
        f"/projects/{project_1.id}/repositories",
        json={
            "name": "Original Repository",
            "url": "https://github.com/example/original.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    repository_id = create_response.json()["id"]

    response = client.put(
        f"/projects/{project_2.id}/repositories/{repository_id}",
        json={
            "name": "Should Not Update",
            "url": "https://github.com/example/should-not-update.git",
            "branch": "develop"
        }
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Repository not found"

    get_response = client.get(
        f"/projects/{project_1.id}/repositories/{repository_id}"
    )

    assert get_response.status_code == 200

    data = get_response.json()

    assert data["name"] == "Original Repository"
    assert data["url"] == "https://github.com/example/original.git"
    assert data["branch"] == "main"


def test_delete_repository_api(client, db_session):
    from app.models import Project

    project = Project(
        name="API Delete Repository Project",
        description="Project for repository delete test"
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    create_response = client.post(
        f"/projects/{project.id}/repositories",
        json={
            "name": "Delete Repository",
            "url": "https://github.com/example/delete-repository.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    repository = create_response.json()

    response = client.delete(
        f"/projects/{project.id}/repositories/{repository['id']}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == repository["id"]
    assert data["project_id"] == project.id
    assert data["name"] == "Delete Repository"
    assert data["url"] == "https://github.com/example/delete-repository.git"
    assert data["branch"] == "main"

    get_response = client.get(
        f"/projects/{project.id}/repositories/{repository['id']}"
    )

    assert get_response.status_code == 404
    assert get_response.json()["detail"] == "Repository not found"


def test_delete_repository_wrong_project_api(client, db_session):
    from app.models import Project

    project_1 = Project(
        name="API Delete Wrong Project One",
        description="First delete project"
    )

    project_2 = Project(
        name="API Delete Wrong Project Two",
        description="Second delete project"
    )

    db_session.add_all([project_1, project_2])
    db_session.commit()
    db_session.refresh(project_1)
    db_session.refresh(project_2)

    create_response = client.post(
        f"/projects/{project_1.id}/repositories",
        json={
            "name": "Repository To Protect",
            "url": "https://github.com/example/protected.git",
            "branch": "main"
        }
    )

    assert create_response.status_code == 200

    repository_id = create_response.json()["id"]

    response = client.delete(
        f"/projects/{project_2.id}/repositories/{repository_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Repository not found"

    get_response = client.get(
        f"/projects/{project_1.id}/repositories/{repository_id}"
    )

    assert get_response.status_code == 200

    data = get_response.json()

    assert data["id"] == repository_id
    assert data["project_id"] == project_1.id
    assert data["name"] == "Repository To Protect"