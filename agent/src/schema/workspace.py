"""Pydantic schemas for workspace management and project memberships."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from src.schema.project import ProjectSummarySchema


class WorkspaceCreateRequest(BaseModel):
    """Request payload to create a new workspace."""

    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: bool = False
    project_ids: List[int] = Field(default_factory=list)


class WorkspaceUpdateRequest(BaseModel):
    """Request payload to update an existing workspace."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: Optional[bool] = None


class WorkspaceAddProjectsRequest(BaseModel):
    """Request payload to associate one or more projects with a workspace."""

    project_ids: List[int] = Field(..., min_length=1)


class WorkspaceSummarySchema(BaseModel):
    """Workspace listing representation."""

    id: int
    name: str
    description: Optional[str] = None
    is_default: bool
    project_count: int
    last_used_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class WorkspaceDetailSchema(WorkspaceSummarySchema):
    """Detailed workspace view including assigned projects."""

    projects: List[ProjectSummarySchema]
