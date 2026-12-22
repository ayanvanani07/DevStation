"""Pydantic schemas for API Workbench environments and masked variables."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class EnvVariableInputSchema(BaseModel):
    key: str = Field(..., min_length=1, max_length=120)
    value: Optional[str] = None
    is_sensitive: bool = False
    preserve_existing_secret: bool = False


class EnvVariableOutputSchema(BaseModel):
    id: int
    key: str
    value: Optional[str] = None
    masked_value: Optional[str] = None
    is_sensitive: bool
    has_secret: bool


class ApiEnvironmentCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    scope: str = Field(default="environment")  # global | environment | collection
    collection_id: Optional[int] = None
    is_active: bool = False
    variables: List[EnvVariableInputSchema] = Field(default_factory=list)


class ApiEnvironmentUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    scope: Optional[str] = None
    collection_id: Optional[int] = None
    variables: Optional[List[EnvVariableInputSchema]] = None


class ApiEnvironmentSchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    is_active: bool
    scope: str
    collection_id: Optional[int] = None
    variables: List[EnvVariableOutputSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
