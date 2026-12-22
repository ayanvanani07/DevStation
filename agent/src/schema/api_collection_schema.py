"""Pydantic schemas for API collections, folders, and Postman/OpenAPI import-export."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from src.schema.api_request_schema import SavedRequestSchema


class CollectionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    workspace_id: Optional[int] = None


class CollectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    workspace_id: Optional[int] = None


class FolderCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    parent_folder_id: Optional[int] = None
    position: int = 0


class FolderUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    parent_folder_id: Optional[int] = None
    position: Optional[int] = None


class ApiFolderSchema(BaseModel):
    id: int
    collection_id: int
    parent_folder_id: Optional[int] = None
    name: str
    position: int
    created_at: datetime
    updated_at: datetime


class CollectionSummarySchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    workspace_id: Optional[int] = None
    folder_count: int
    request_count: int
    created_at: datetime
    updated_at: datetime


class CollectionDetailSchema(CollectionSummarySchema):
    folders: List[ApiFolderSchema] = Field(default_factory=list)
    requests: List[SavedRequestSchema] = Field(default_factory=list)


class ImportRequestPayload(BaseModel):
    format: str = Field(default="auto")  # auto | postman_v2_1 | openapi_3
    content: str = Field(..., min_length=2)
    preview_only: bool = True
    workspace_id: Optional[int] = None
    collection_name_override: Optional[str] = None


class ImportedRequestPreview(BaseModel):
    name: str
    method: str
    url: str
    folder_name: Optional[str] = None


class ImportResponseSchema(BaseModel):
    detected_format: str
    collection_name: str
    description: Optional[str] = None
    folders_count: int
    requests_count: int
    preview_requests: List[ImportedRequestPreview] = Field(default_factory=list)
    unsupported_features: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    imported_collection_id: Optional[int] = None


class ExportRequestPayload(BaseModel):
    collection_id: int
    format: str = Field(default="postman_v2_1")  # postman_v2_1 | openapi_3


class ExportResponseSchema(BaseModel):
    format: str
    filename: str
    content: Dict[str, Any]
