import pytest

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
            from app.models import Project

            cleanup_db.query(Project).delete()
            cleanup_db.commit()
        finally:
            cleanup_db.close()