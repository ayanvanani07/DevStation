"""Pydantic schemas for project registration, discovery, structure browsing, and actions."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ProjectTechnologySchema(BaseModel):
    """Serialized technology item detected in a project."""

    id: Optional[int] = None
    name: str
    category: str
    version: Optional[str] = None
    detection_source: str


class ProjectInspectRequest(BaseModel):
    """Request body for read-only inspection of a local directory."""

    path: str = Field(..., min_length=1, max_length=1024)


class ProjectInspectResponse(BaseModel):
    """Discovery inspection result returned before or during project registration."""

    suggested_name: str
    path: str
    primary_technology: str
    detected_technologies: List[str]
    detected_frameworks: List[str]
    package_manager: Optional[str] = None
    manifest_files: List[str]
    has_git: bool
    git_branch: Optional[str] = None
    git_remote_url: Optional[str] = None
    last_modified_at: Optional[str] = None
    already_registered: bool = False
    existing_project_id: Optional[int] = None
    technology_items: List[ProjectTechnologySchema]


class ProjectCreateRequest(BaseModel):
    """Request payload to register an existing local project directory."""

    name: Optional[str] = Field(default=None, max_length=160)
    path: str = Field(..., min_length=1, max_length=1024)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: str = Field(default="application", min_length=1, max_length=80)
    primary_technology: Optional[str] = Field(default=None, max_length=80)
    tags: List[str] = Field(default_factory=list)
    git_remote_url: Optional[str] = Field(default=None, max_length=512)
    is_favorite: bool = False
    workspace_id: Optional[int] = None


class ProjectUpdateRequest(BaseModel):
    """Request payload to update metadata for an existing registered project."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=80)
    primary_technology: Optional[str] = Field(default=None, min_length=1, max_length=80)
    tags: Optional[List[str]] = None
    git_remote_url: Optional[str] = Field(default=None, max_length=512)
    is_favorite: Optional[bool] = None


class ProjectFavoriteRequest(BaseModel):
    """Optional explicit favorite toggle state."""

    is_favorite: Optional[bool] = None


class ProjectOpenEditorRequest(BaseModel):
    """Optional editor identifier to launch."""

    editor_id: Optional[str] = None


class ProjectWorkspaceRef(BaseModel):
    """Minimal workspace reference attached to project details."""

    id: int
    name: str
    is_default: bool


class ProjectActivitySchema(BaseModel):
    """Auditable activity entry for a project."""

    id: int
    action: str
    message: str
    created_at: datetime


class EditorInfoSchema(BaseModel):
    """Detected code editor executable available on host."""

    id: str
    name: str
    executable: str


class ProjectSummarySchema(BaseModel):
    """Compact project representation used in dashboards and workspace lists."""

    id: int
    name: str
    path: str
    description: Optional[str] = None
    category: str
    primary_technology: str
    detected_technologies: List[str]
    detected_frameworks: List[str]
    package_manager: Optional[str] = None
    tags: List[str]
    has_git: bool
    git_branch: Optional[str] = None
    git_remote_url: Optional[str] = None
    is_favorite: bool
    last_opened_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ProjectDetailSchema(ProjectSummarySchema):
    """Detailed project representation including normalized technologies and activity."""

    technologies: List[ProjectTechnologySchema]
    workspaces: List[ProjectWorkspaceRef]
    activities: List[ProjectActivitySchema]
    available_editors: List[EditorInfoSchema]


class StructureEntrySchema(BaseModel):
    """Single file or directory entry within a registered project root."""

    name: str
    relative_path: str
    is_directory: bool
    size: Optional[int] = None
    modified_at: Optional[str] = None
    is_sensitive: bool = False


class ProjectStructureResponse(BaseModel):
    """Directory listing or safe read-only file preview response."""

    project_id: int
    current_path: str
    parent_path: Optional[str] = None
    mode: str  # "directory" | "file"
    entries: List[StructureEntrySchema] = Field(default_factory=list)
    file_content: Optional[str] = None
    preview_blocked: bool = False
    preview_reason: Optional[str] = None


class GitRemoteSchema(BaseModel):
    name: str
    url: str


class GitCommitSchema(BaseModel):
    hash: str
    short_hash: str
    message: str
    author: str
    date: str


class ProjectGitResponse(BaseModel):
    """Git repository status inspected via Git CLI."""

    is_git_repo: bool
    branch: Optional[str] = None
    is_dirty: bool = False
    changed_files_count: int = 0
    staged_count: int = 0
    untracked_count: int = 0
    remotes: List[GitRemoteSchema] = Field(default_factory=list)
    last_commit: Optional[GitCommitSchema] = None
    error: Optional[str] = None


class ProjectActionResponse(BaseModel):
    """Response for open-folder and open-editor operations."""

    success: bool
    message: str
    editor: Optional[EditorInfoSchema] = None
