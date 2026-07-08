"""Repository (codebase) request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.repository import RepositorySourceType, RepositoryStatus


class RepositoryCreateFromGithub(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    github_url: str = Field(description="HTTPS clone URL, e.g. https://github.com/org/repo.git")
    description: str | None = None


class RepositoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    description: str | None
    source_type: RepositorySourceType
    source_url: str | None
    status: RepositoryStatus
    file_count: int
    size_bytes: int
    repo_metadata: dict
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class RepositoryUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
