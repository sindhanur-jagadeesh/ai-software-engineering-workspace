import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Project, Repository, RepositoryAnalysis  # noqa: F401

load_dotenv()


def validate_test_database_url(
    test_database_url: str | None,
    app_database_url: str | None = None,
) -> str:
    """Fail closed if TEST_DATABASE_URL is missing or unsafe for destructive tests."""
    if not test_database_url or not test_database_url.strip():
        raise RuntimeError(
            "TEST_DATABASE_URL must be explicitly configured to run destructive tests."
        )

    normalized_test = test_database_url.strip()
    if app_database_url and normalized_test == app_database_url.strip():
        raise RuntimeError("Refusing to run tests: TEST_DATABASE_URL must not match DATABASE_URL.")

    parsed = urlparse(normalized_test)
    scheme = parsed.scheme.lower()

    if scheme.startswith("sqlite"):
        if ":memory:" in normalized_test:
            return normalized_test
        if "test" not in parsed.path.lower():
            raise RuntimeError(
                "Unsafe SQLite TEST_DATABASE_URL: filename must contain 'test' or use ':memory:'."
            )
        return normalized_test

    if scheme.startswith("postgresql") or scheme.startswith("postgres"):
        db_name = parsed.path.lstrip("/").lower()
        if not db_name or ("test" not in db_name):
            raise RuntimeError(
                "Unsafe PostgreSQL TEST_DATABASE_URL: database name must contain 'test' "
                "(e.g. 'ai_workspace_test')."
            )
        return normalized_test

    raise RuntimeError(
        f"Unsupported TEST_DATABASE_URL scheme: '{scheme}'. "
        "Use an isolated PostgreSQL or SQLite test database."
    )


TEST_DATABASE_URL = validate_test_database_url(
    os.getenv("TEST_DATABASE_URL"),
    os.getenv("DATABASE_URL"),
)

test_engine = create_engine(TEST_DATABASE_URL)

TestSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


def create_test_tables():
    # Re-verify safety before any destructive drop operation.
    validate_test_database_url(TEST_DATABASE_URL, os.getenv("DATABASE_URL"))
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
