"""Legacy database initialization helpers.

Schema management has moved to Alembic migrations under ``backend/alembic/``.
Use ``alembic upgrade head`` for fresh databases and upgrades.
"""

from app.database import Base, engine
from app.models import Project, Repository, RepositoryAnalysis  # noqa: F401


def create_tables():
    """Create tables directly from metadata (prefer ``alembic upgrade head``)."""
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    Base.metadata.create_all(bind=engine)


def upgrade_schema():
    """Deprecated wrapper kept for backward compatibility.

    Run ``alembic upgrade head`` instead. For databases initialized prior to
    Alembic, run ``alembic stamp 0001_initial_schema && alembic upgrade head``.
    """
    raise RuntimeError(
        "Ad hoc schema upgrades have been replaced by Alembic. "
        "Run 'alembic upgrade head' from the backend directory."
    )
