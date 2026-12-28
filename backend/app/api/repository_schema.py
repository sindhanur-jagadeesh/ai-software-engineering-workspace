from datetime import datetime

from pydantic import BaseModel


class RepositoryCreate(BaseModel):
    name: str
    url: str
    branch: str = "main"


class RepositoryResponse(BaseModel):
    id: int
    project_id: int
    name: str
    url: str
    branch: str
    status: str
    processed_at: datetime | None
    processing_error: str | None
    created_at: datetime
