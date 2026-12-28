import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.tests.test_database import TestSessionLocal, create_test_tables


@pytest.fixture
def db_session():
    create_test_tables()

    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()

        cleanup_db = TestSessionLocal()
        try:
            from app.models import Project, Repository, RepositoryAnalysis

            cleanup_db.query(RepositoryAnalysis).delete()
            cleanup_db.query(Repository).delete()
            cleanup_db.query(Project).delete()
            cleanup_db.commit()
        finally:
            cleanup_db.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
