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
    created_at: datetime