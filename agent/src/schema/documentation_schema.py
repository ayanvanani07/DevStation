"""Pydantic schemas for Phase 11 Documentation, OpenAPI Viewer, Snippets, and Utilities."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentationFileEntrySchema(BaseModel):
    project_id: int
    file_path: str
    name: str
    category: str  # markdown | reference | openapi | config
    size_bytes: int
    modified_at: datetime
    title: Optional[str] = None
    headings: List[str] = Field(default_factory=list)


class DocumentationTreeNodeSchema(BaseModel):
    name: str
    path: str
    node_type: str  # directory | file
    category: Optional[str] = None
    children: List["DocumentationTreeNodeSchema"] = Field(default_factory=list)


DocumentationTreeNodeSchema.model_rebuild()


class DocumentationDiscoveryResponse(BaseModel):
    project_id: int
    project_name: str
    project_path: str
    ignored_dirs: List[str]
    total_files: int
    markdown_count: int
    openapi_count: int
    config_count: int
    files: List[DocumentationFileEntrySchema]


class DocumentationFileContentResponse(BaseModel):
    project_id: int
    file_path: str
    name: str
    category: str
    size_bytes: int
    modified_at: datetime
    content_hash: str
    content: str
    sanitized_html: Optional[str] = None
    headings: List[Dict[str, Any]] = Field(default_factory=list)
    blocked_elements: List[str] = Field(default_factory=list)


class DocumentationFileWriteRequest(BaseModel):
    project_id: int
    file_path: str = Field(min_length=1, max_length=512)
    content: str = Field(max_length=1_048_576)
    confirm_overwrite: bool = False


class MarkdownPreviewRequest(BaseModel):
    content: str = Field(max_length=1_048_576)
    project_id: Optional[int] = None
    allow_external_images: bool = False


class MarkdownPreviewResponse(BaseModel):
    sanitized_html: str
    headings: List[Dict[str, Any]] = Field(default_factory=list)
    blocked_elements: List[str] = Field(default_factory=list)


class DocumentationTemplateSchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    template_type: str
    template_content: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentationGenerateRequest(BaseModel):
    project_id: int
    template_type: str = Field(min_length=1, max_length=64)
    destination_path: str = Field(min_length=1, max_length=512)
    confirm_overwrite: bool = False
    fields: Dict[str, Any] = Field(default_factory=dict)


class DocumentationGenerateResponse(BaseModel):
    project_id: int
    template_type: str
    destination_path: str
    generated_markdown: str
    sanitized_html: str
    missing_fields: List[str] = Field(default_factory=list)
    saved: bool = False


class OpenApiValidateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2_097_152)
    source_name: str = "custom-openapi"


class OpenApiDocumentListItem(BaseModel):
    document_id: str
    project_id: int
    file_path: str
    title: str
    openapi_version: str
    endpoint_count: int
    valid: bool
    errors: List[str] = Field(default_factory=list)


class ConfigFieldExplanationSchema(BaseModel):
    field: str
    explanation: str
    value_preview: Optional[str] = None
    has_example_value: bool = False


class ProjectConfigFileSchema(BaseModel):
    file_path: str
    config_type: str
    content: str
    explanations: List[ConfigFieldExplanationSchema] = Field(default_factory=list)
    env_variables: List[Dict[str, Any]] = Field(default_factory=list)


class CodeSnippetCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    language: str = Field(default="plaintext", min_length=1, max_length=48)
    code_content: str = Field(min_length=1, max_length=256_000)
    tags: List[str] = Field(default_factory=list)
    is_favorite: bool = False
    project_id: Optional[int] = None


class CodeSnippetUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    language: Optional[str] = Field(default=None, min_length=1, max_length=48)
    code_content: Optional[str] = Field(default=None, min_length=1, max_length=256_000)
    tags: Optional[List[str]] = None
    is_favorite: Optional[bool] = None
    project_id: Optional[int] = None


class CodeSnippetSchema(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    language: str
    code_content: str
    tags: List[str] = Field(default_factory=list)
    is_favorite: bool
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SearchResultItemSchema(BaseModel):
    source_type: str  # documentation | snippet | openapi
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    file_path: Optional[str] = None
    snippet_id: Optional[int] = None
    title: str
    matched_context: str
    headings: List[str] = Field(default_factory=list)


class DocumentationHistorySchema(BaseModel):
    id: int
    project_id: int
    project_name: Optional[str] = None
    file_path: str
    action: str
    accessed_at: datetime


class YamlConvertRequest(BaseModel):
    content: str = Field(max_length=512_000)
    mode: str = Field(default="format")  # format | validate | yaml_to_json | json_to_yaml


class HashRequest(BaseModel):
    text: str = Field(max_length=512_000)
    algorithm: str = Field(default="sha256")  # md5 | sha1 | sha256 | sha512


class RegexTestRequest(BaseModel):
    pattern: str = Field(max_length=2000)
    text: str = Field(max_length=200_000)
    flags: str = Field(default="")


class JwtDecodeRequest(BaseModel):
    token: str = Field(max_length=32_000)
