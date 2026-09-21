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