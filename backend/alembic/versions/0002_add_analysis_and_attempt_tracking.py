"""Add processing attempt tracking and repository_analyses table.

Revision ID: 0002_add_analysis_and_attempt_tracking
Revises: 0001_initial_schema
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_add_analysis_and_attempt_tracking"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PortableJSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("repositories") as batch_op:
        batch_op.add_column(sa.Column("processing_started_at", sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column("processing_attempt_id", sa.String(length=64), nullable=True))

    op.create_table(
        "repository_analyses",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "repository_id",
            sa.Integer(),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.String(length=16), nullable=False, server_default="1.0"),
        sa.Column("analyzed_url", sa.String(length=500), nullable=False),
        sa.Column("analyzed_branch", sa.String(length=255), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(), nullable=False),
        sa.Column("processing_duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("file_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_file_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("function_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("class_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("import_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("indexable_document_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("language_distribution", PortableJSON, nullable=False),
        sa.Column("structure", PortableJSON, nullable=False),
        sa.Column("file_summaries", PortableJSON, nullable=False),
        sa.UniqueConstraint("repository_id", name="uq_repository_analyses_repository_id"),
    )
    op.create_index("ix_repository_analyses_id", "repository_analyses", ["id"])
    op.create_index(
        "ix_repository_analyses_repository_id",
        "repository_analyses",
        ["repository_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_repository_analyses_repository_id", table_name="repository_analyses")
    op.drop_index("ix_repository_analyses_id", table_name="repository_analyses")
    op.drop_table("repository_analyses")

    with op.batch_alter_table("repositories") as batch_op:
        batch_op.drop_column("processing_attempt_id")
        batch_op.drop_column("processing_started_at")
