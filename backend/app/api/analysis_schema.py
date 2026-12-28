from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileSummaryResponse(BaseModel):
    relative_path: str
    language: str
    size_bytes: int
    line_count: int
    chunk_count: int
    function_count: int
    class_count: int
    import_count: int
    functions: list[str]
    classes: list[str]
    imports: list[str]
    parse_error: str | None = None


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
