from sqlalchemy import inspect, text

from app.database import Base, engine
from app.models import Project


def create_tables():
    Base.metadata.create_all(bind=engine)


def upgrade_schema():
    """Idempotently add repository processing columns without data loss.

    Alembic is not yet configured in this project, so this lightweight
    DDL upgrade is used to evolve the existing database schema without
    dropping tables or discarding records.

    - On a fresh database, ``Base.metadata.create_all`` creates the full
      schema (including the new columns) and is a no-op for existing
      tables, so existing data is preserved.
    - On an existing database, the ``ALTER TABLE ... ADD COLUMN IF NOT
      EXISTS`` statements add only the missing columns and are safe to
      re-run.
    """
    Base.metadata.create_all(bind=engine)

    if not inspect(engine).has_table("repositories"):
        return

    statements = [
        (
            "ALTER TABLE repositories ADD COLUMN IF NOT EXISTS "
            "status VARCHAR(20) NOT NULL DEFAULT 'pending'"
        ),
        (
            "ALTER TABLE repositories ADD COLUMN IF NOT EXISTS "
            "processed_at TIMESTAMP"
        ),
        (
            "ALTER TABLE repositories ADD COLUMN IF NOT EXISTS "
            "processing_error TEXT"
        ),
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
