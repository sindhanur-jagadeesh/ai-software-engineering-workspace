from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FileSummaryResponse(BaseModel):
    relative_path: str = Field(min_length=1)
    language: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)
    line_count: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    function_count: int = Field(ge=0)
    class_count: int = Field(ge=0)
    import_count: int = Field(ge=0)
    functions: list[str]
    classes: list[str]
    imports: list[str]
    parse_error: str | None = None


class AnalysisStructure(BaseModel):
    total_files: int = Field(ge=0)
    languages: list[str]
    files_by_language: dict[str, list[str]]


class AnalysisPayload(BaseModel):
    """Strict validation schema enforced before persisting analysis and completing a repo."""

    schema_version: str = Field(min_length=1, max_length=16)
    analyzed_url: str = Field(min_length=1, max_length=500)
    analyzed_branch: str = Field(min_length=1, max_length=255)
    commit_sha: str | None = Field(default=None, max_length=64)
    processing_duration_ms: int = Field(ge=0)
    file_count: int = Field(ge=0)
    skipped_file_count: int = Field(ge=0)
    function_count: int = Field(ge=0)
    class_count: int = Field(ge=0)
    import_count: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    indexable_document_count: int = Field(ge=0)
    language_distribution: dict[str, int]
    structure: AnalysisStructure
    file_summaries: list[FileSummaryResponse]

    @field_validator("language_distribution")
    @classmethod
    def _validate_non_negative_counts(cls, value: dict[str, int]) -> dict[str, int]:
        for language, count in value.items():
            if not language or count < 0:
                raise ValueError("language_distribution keys must be non-empty and counts >= 0")
        return value


class RepositoryAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    schema_version: str
    analyzed_url: str
    analyzed_branch: str
    commit_sha: str | None
    analyzed_at: datetime
    processing_duration_ms: int
    file_count: int
    skipped_file_count: int
    function_count: int
    class_count: int
    import_count: int
    chunk_count: int
    indexable_document_count: int
    language_distribution: dict[str, int]
    structure: dict


class RepositoryAnalysisFilesResponse(BaseModel):
    repository_id: int
    total: int
    offset: int
    limit: int
    items: list[FileSummaryResponse]
