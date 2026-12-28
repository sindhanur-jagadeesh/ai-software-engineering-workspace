from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Use native JSONB on PostgreSQL for indexing/queryability while remaining
# portable to SQLite in lightweight unit tests.
PortableJSON = JSON().with_variant(JSONB(), "postgresql")


class RepositoryAnalysis(Base):
    __tablename__ = "repository_analyses"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    schema_version: Mapped[str] = mapped_column(String(16), default="1.0", nullable=False)
    analyzed_url: Mapped[str] = mapped_column(String(500), nullable=False)
    analyzed_branch: Mapped[str] = mapped_column(String(255), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)

    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    processing_duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    file_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_file_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    function_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    class_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    import_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    indexable_document_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    language_distribution: Mapped[dict] = mapped_column(
        PortableJSON,
        default=dict,
        nullable=False,
    )
    structure: Mapped[dict] = mapped_column(
        PortableJSON,
        default=dict,
        nullable=False,
    )
    file_summaries: Mapped[list] = mapped_column(
        PortableJSON,
        default=list,
        nullable=False,
    )
