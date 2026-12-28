from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_fresh_migration_upgrade_downgrade_and_data_preservation(tmp_path, monkeypatch):
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _alembic_config(db_url)

    # Upgrade fresh DB to 0001 and insert legacy rows.
    command.upgrade(cfg, "0001_initial_schema")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO projects (name, description, created_at) "
                "VALUES ('Legacy Project', 'Before 0002', '2026-01-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO repositories (project_id, name, url, branch, status, created_at) "
                "VALUES (1, 'Legacy Repo', 'https://github.com/example/legacy.git', 'main', "
                "'pending', '2026-01-01 00:00:00')"
            )
        )

    # Upgrade to head preserves existing rows and creates repository_analyses.
    command.upgrade(cfg, "head")
    inspector = inspect(engine)
    assert inspector.has_table("repository_analyses")
    repo_cols = {col["name"] for col in inspector.get_columns("repositories")}
    assert {"processing_started_at", "processing_attempt_id"}.issubset(repo_cols)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM projects")).scalar() == "Legacy Project"
        assert conn.execute(text("SELECT name FROM repositories")).scalar() == "Legacy Repo"

    # Downgrade back to 0001 removes new table and columns cleanly.
    command.downgrade(cfg, "0001_initial_schema")
    inspector = inspect(engine)
    assert not inspector.has_table("repository_analyses")
    repo_cols_after = {col["name"] for col in inspector.get_columns("repositories")}
    assert "processing_attempt_id" not in repo_cols_after
    engine.dispose()
