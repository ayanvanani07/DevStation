"""Pydantic schemas for Phase 4 Terminal Workspace APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


ShellType = Literal["cmd", "powershell", "pwsh", "git_bash", "wsl"]


class ShellInfoSchema(BaseModel):
    shell_type: str
    display_name: str
    available: bool
    executable_path: Optional[str] = None
    version: Optional[str] = None
    startup_args: List[str] = Field(default_factory=list)
    distributions: List[str] = Field(default_factory=list)
    default_distribution: Optional[str] = None
    notes: Optional[str] = None


class TerminalProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    shell_type: ShellType = "powershell"
    starting_directory: Optional[str] = Field(default=None, max_length=1024)
    env_vars: Dict[str, str] = Field(default_factory=dict)
    startup_command: Optional[str] = Field(default=None, max_length=512)
    startup_approved: bool = False
    font_size: int = Field(default=13, ge=10, le=28)
    font_family: str = Field(default="'JetBrains Mono', monospace", max_length=160)
    theme_mode: str = Field(default="monochrome-dark", max_length=32)


class TerminalProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    shell_type: Optional[ShellType] = None
    starting_directory: Optional[str] = Field(default=None, max_length=1024)
    env_vars: Optional[Dict[str, str]] = None
    startup_command: Optional[str] = Field(default=None, max_length=512)
    startup_approved: Optional[bool] = None
    font_size: Optional[int] = Field(default=None, ge=10, le=28)
    font_family: Optional[str] = Field(default=None, max_length=160)
    theme_mode: Optional[str] = Field(default=None, max_length=32)


class TerminalProfileSchema(BaseModel):
    id: int
    name: str
    shell_type: str
    starting_directory: Optional[str] = None
    env_vars: Dict[str, str] = Field(default_factory=dict)
    startup_command: Optional[str] = None
    startup_approved: bool
    font_size: int
    font_family: str
    theme_mode: str
    created_at: datetime
    updated_at: datetime


class TerminalSessionCreate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    shell_type: Optional[ShellType] = None
    working_directory: Optional[str] = Field(default=None, max_length=1024)
    project_id: Optional[int] = None
    profile_id: Optional[int] = None
    cols: int = Field(default=100, ge=20, le=400)
    rows: int = Field(default=28, ge=5, le=160)
    split_group: Optional[str] = Field(default=None, max_length=64)
    sort_order: int = Field(default=0, ge=0, le=1000)
    wsl_distribution: Optional[str] = Field(default=None, max_length=120)
    execute_profile_startup: bool = False


class TerminalSessionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    split_group: Optional[str] = Field(default=None, max_length=64)
    sort_order: Optional[int] = Field(default=None, ge=0, le=1000)


class TerminalResizeRequest(BaseModel):
    cols: int = Field(..., ge=20, le=400)
    rows: int = Field(..., ge=5, le=160)


class TerminalInputRequest(BaseModel):
    data: str = Field(..., min_length=1, max_length=65536)


class TerminalExecuteCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=4000)
    append_newline: bool = True

    @field_validator("command")
    @classmethod
    def _strip_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Command cannot be empty.")
        return value


class TerminalSessionSchema(BaseModel):
    id: int
    session_uid: str
    name: str
    shell_type: str
    shell_path: Optional[str] = None
    working_directory: str
    project_id: Optional[int] = None
    profile_id: Optional[int] = None
    pty_backend: str
    conpty_supported: bool
    pid: Optional[int] = None
    status: str
    exit_code: Optional[int] = None
    cols: int
    rows: int
    split_group: Optional[str] = None
    sort_order: int
    started_at: datetime
    ended_at: Optional[datetime] = None
    live: bool = False
    recent_output: Optional[str] = None


class TerminalCommandHistorySchema(BaseModel):
    id: int
    session_uid: Optional[str] = None
    project_id: Optional[int] = None
    shell_type: str
    working_directory: str
    command_redacted: str
    exit_code: Optional[int] = None
    status: str
    executed_at: datetime


class CommandPresetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="general", min_length=1, max_length=64)
    technology: str = Field(default="any", min_length=1, max_length=64)
    command: str = Field(..., min_length=1, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=500)


class CommandPresetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    category: Optional[str] = Field(default=None, min_length=1, max_length=64)
    technology: Optional[str] = Field(default=None, min_length=1, max_length=64)
    command: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=500)


class CommandPresetSchema(BaseModel):
    id: int
    name: str
    category: str
    technology: str
    command: str
    description: Optional[str] = None
    is_builtin: bool
    created_at: datetime


class TerminalLayoutReorderItem(BaseModel):
    session_uid: str
    sort_order: int = Field(..., ge=0, le=1000)
    split_group: Optional[str] = Field(default=None, max_length=64)


class TerminalLayoutReorderRequest(BaseModel):
    items: List[TerminalLayoutReorderItem] = Field(default_factory=list)


class TerminalWorkspaceSnapshot(BaseModel):
    shells: List[ShellInfoSchema]
    sessions: List[TerminalSessionSchema]
    profiles: List[TerminalProfileSchema]
    presets: List[CommandPresetSchema]
    default_shell: Optional[str] = None
    conpty_available: bool = False
    limitations: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)
