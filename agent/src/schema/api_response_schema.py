"""Pydantic schemas for HTTP execution responses, validation, assertions, and redacted history."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ResponseHeaderSchema(BaseModel):
    key: str
    value: str


class ResponseCookieSchema(BaseModel):
    name: str
    value: str
    domain: str
    path: str


class AssertionResultSchema(BaseModel):
    type: str
    target: Optional[str] = None
    expected: Optional[str] = None
    actual: Optional[str] = None
    passed: bool
    message: str


class AssertionsSummarySchema(BaseModel):
    total: int
    passed: int
    failed: int
    results: List[AssertionResultSchema] = Field(default_factory=list)


class HttpExecutionResponseSchema(BaseModel):
    success: bool
    status_code: int
    status_text: str
    final_url: str
    redacted_url: str
    duration_ms: float
    size_bytes: int
    content_type: Optional[str] = None
    is_json: bool = False
    is_binary: bool = False
    is_html: bool = False
    truncated: bool = False
    pretty_body: Optional[str] = None
    raw_body: Optional[str] = None
    binary_base64: Optional[str] = None
    headers: List[ResponseHeaderSchema] = Field(default_factory=list)
    cookies: List[ResponseCookieSchema] = Field(default_factory=list)
    notice: Optional[str] = None
    unresolved_variables: List[str] = Field(default_factory=list)
    assertions: Optional[AssertionsSummarySchema] = None
    history_id: Optional[int] = None
    client_context: str = "local_desktop"


class RequestValidationResponseSchema(BaseModel):
    valid: bool
    client_context: str
    resolved_url: Optional[str] = None
    unresolved_variables: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class HistorySummarySchema(BaseModel):
    id: int
    saved_request_id: Optional[int] = None
    collection_id: Optional[int] = None
    request_name: str
    method: str
    redacted_url: str
    status_code: Optional[int] = None
    duration_ms: Optional[float] = None
    response_size: int
    response_content_type: Optional[str] = None
    execution_status: str
    error_message: Optional[str] = None
    assertions_summary: Optional[Dict[str, Any]] = None
    executed_at: datetime


class HistoryDetailSchema(HistorySummarySchema):
    redacted_request_snapshot: Dict[str, Any] = Field(default_factory=dict)
