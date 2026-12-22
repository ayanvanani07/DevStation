"""Pydantic schemas for HTTP request configuration, validation, execution, and saved requests."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class KeyValueItemSchema(BaseModel):
    key: str = ""
    value: str = ""
    enabled: bool = True


class MultipartFieldSchema(BaseModel):
    key: str = ""
    value: str = ""
    field_type: str = "text"  # "text" | "file"
    file_path: Optional[str] = None
    enabled: bool = True


class RequestBodyConfigSchema(BaseModel):
    type: str = "none"  # none | json | raw | form_urlencoded | multipart
    text: str = ""
    form_fields: List[KeyValueItemSchema] = Field(default_factory=list)
    multipart_fields: List[MultipartFieldSchema] = Field(default_factory=list)


class RequestAuthInputSchema(BaseModel):
    """Auth configuration supplied by the UI or stored safely via secret_ref."""

    type: str = "none"  # none | bearer | basic | api_key
    token: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    api_key_name: Optional[str] = None
    api_key_value: Optional[str] = None
    api_key_location: str = "header"  # header | query
    secret_ref: Optional[str] = None
    clear_secret: bool = False


class RequestAuthOutputSchema(BaseModel):
    """Masked auth metadata returned to frontend (never returns raw secrets)."""

    type: str = "none"
    username: Optional[str] = None
    api_key_name: Optional[str] = None
    api_key_location: str = "header"
    has_secret: bool = False
    masked_secret: Optional[str] = None
    token_template: Optional[str] = None


class AssertionRuleSchema(BaseModel):
    id: Optional[str] = None
    type: str  # status_code | response_time_ms | header_exists | json_field_exists | json_field_equals | json_field_type
    target: Optional[str] = None
    expected: Optional[str] = None
    enabled: bool = True


class RequestConfigurationInputSchema(BaseModel):
    headers: List[KeyValueItemSchema] = Field(default_factory=list)
    query_params: List[KeyValueItemSchema] = Field(default_factory=list)
    body: RequestBodyConfigSchema = Field(default_factory=RequestBodyConfigSchema)
    auth: RequestAuthInputSchema = Field(default_factory=RequestAuthInputSchema)
    assertions: List[AssertionRuleSchema] = Field(default_factory=list)
    timeout_seconds: float = Field(default=15.0, ge=1.0, le=60.0)
    follow_redirects: bool = True
    verify_tls: bool = True
    confirm_insecure_tls: bool = False


class RequestConfigurationOutputSchema(BaseModel):
    headers: List[KeyValueItemSchema] = Field(default_factory=list)
    query_params: List[KeyValueItemSchema] = Field(default_factory=list)
    body: RequestBodyConfigSchema = Field(default_factory=RequestBodyConfigSchema)
    auth: RequestAuthOutputSchema = Field(default_factory=RequestAuthOutputSchema)
    assertions: List[AssertionRuleSchema] = Field(default_factory=list)
    timeout_seconds: float = 15.0
    follow_redirects: bool = True
    verify_tls: bool = True
    confirm_insecure_tls: bool = False


class ExecuteHttpRequestPayload(BaseModel):
    name: str = Field(default="Ad-hoc Request", max_length=200)
    method: str = Field(default="GET", max_length=16)
    url: str = Field(..., min_length=1, max_length=2048)
    saved_request_id: Optional[int] = None
    collection_id: Optional[int] = None
    environment_id: Optional[int] = None
    configuration: RequestConfigurationInputSchema = Field(
        default_factory=RequestConfigurationInputSchema
    )


class ValidateHttpRequestPayload(BaseModel):
    method: str = "GET"
    url: str = ""
    environment_id: Optional[int] = None
    collection_id: Optional[int] = None
    configuration: RequestConfigurationInputSchema = Field(
        default_factory=RequestConfigurationInputSchema
    )


class SaveHttpRequestPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    method: str = Field(default="GET", max_length=16)
    url: str = Field(..., min_length=1, max_length=2048)
    collection_id: Optional[int] = None
    folder_id: Optional[int] = None
    position: int = 0
    configuration: RequestConfigurationInputSchema = Field(
        default_factory=RequestConfigurationInputSchema
    )


class UpdateHttpRequestPayload(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    method: Optional[str] = Field(default=None, max_length=16)
    url: Optional[str] = Field(default=None, min_length=1, max_length=2048)
    collection_id: Optional[int] = None
    folder_id: Optional[int] = None
    position: Optional[int] = None
    configuration: Optional[RequestConfigurationInputSchema] = None


class SavedRequestSchema(BaseModel):
    id: int
    collection_id: Optional[int] = None
    folder_id: Optional[int] = None
    name: str
    method: str
    url: str
    position: int
    configuration: RequestConfigurationOutputSchema
    created_at: datetime
    updated_at: datetime


class ExecuteSavedRequestPayload(BaseModel):
    environment_id: Optional[int] = None
