"""Pydantic schemas for Phase 7 Database Management connections, metadata, queries, history, and saved queries."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SSLConfigurationSchema(BaseModel):
    mode: str = Field(default="prefer")  # disable | allow | prefer | require | verify-ca | verify-full
    sslrootcert: Optional[str] = Field(default=None, max_length=1024)


class DriverStatusSchema(BaseModel):
    database_type: str
    available: bool
    driver_version: Optional[str] = None
    install_hint: Optional[str] = None


class DatabaseConnectionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    database_type: str = Field(..., min_length=1, max_length=32)  # sqlite | postgresql | mysql
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    database_name: Optional[str] = Field(default=None, max_length=160)
    username: Optional[str] = Field(default=None, max_length=160)
    password: Optional[str] = Field(default=None, max_length=2048)
    sqlite_file_path: Optional[str] = Field(default=None, max_length=1024)
    ssl_configuration: SSLConfigurationSchema = Field(default_factory=SSLConfigurationSchema)
    is_read_only: bool = False


class DatabaseConnectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    database_type: Optional[str] = Field(default=None, min_length=1, max_length=32)
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    database_name: Optional[str] = Field(default=None, max_length=160)
    username: Optional[str] = Field(default=None, max_length=160)
    password: Optional[str] = Field(default=None, max_length=2048)
    clear_password: bool = False
    sqlite_file_path: Optional[str] = Field(default=None, max_length=1024)
    ssl_configuration: Optional[SSLConfigurationSchema] = None
    is_read_only: Optional[bool] = None


class DatabaseConnectionTestRequest(BaseModel):
    connection_id: Optional[int] = None
    database_type: str = Field(..., min_length=1, max_length=32)
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    database_name: Optional[str] = Field(default=None, max_length=160)
    username: Optional[str] = Field(default=None, max_length=160)
    password: Optional[str] = Field(default=None, max_length=2048)
    sqlite_file_path: Optional[str] = Field(default=None, max_length=1024)
    ssl_configuration: SSLConfigurationSchema = Field(default_factory=SSLConfigurationSchema)
    is_read_only: bool = False


class DatabaseConnectionTestResponse(BaseModel):
    success: bool
    database_type: str
    server_version: Optional[str] = None
    latency_ms: Optional[float] = None
    read_only: bool = False
    message: str
    driver_install_hint: Optional[str] = None


class DatabaseConnectionSchema(BaseModel):
    id: int
    name: str
    database_type: str
    host: Optional[str] = None
    port: Optional[int] = None
    database_name: Optional[str] = None
    username: Optional[str] = None
    sqlite_file_path: Optional[str] = None
    has_password: bool = False
    ssl_configuration: Dict[str, Any] = Field(default_factory=dict)
    is_read_only: bool = False
    status: str = "disconnected"  # disconnected | connected | error
    server_version: Optional[str] = None
    last_error: Optional[str] = None
    last_connected_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class DatabaseSchemaInfo(BaseModel):
    name: str
    table_count: int = 0
    view_count: int = 0
    is_default: bool = False


class DatabaseTableSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_name: str = Field(..., alias="schema", serialization_alias="schema")
    name: str
    table_type: str  # table | view
    row_count: Optional[int] = None


class TableColumnSchema(BaseModel):
    name: str
    data_type: str
    nullable: bool
    default_value: Optional[str] = None
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references: Optional[str] = None


class TableForeignKeySchema(BaseModel):
    column: str
    referenced_schema: str
    referenced_table: str
    referenced_column: str
    on_update: Optional[str] = None
    on_delete: Optional[str] = None


class TableIndexSchema(BaseModel):
    name: str
    unique: bool
    origin: Optional[str] = None
    columns: List[str] = Field(default_factory=list)


class TableConstraintSchema(BaseModel):
    name: str
    type: str
    columns: List[str] = Field(default_factory=list)
    detail: Optional[str] = None


class TableDetailSchema(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_name: str = Field(..., alias="schema", serialization_alias="schema")
    name: str
    table_type: str
    row_count: Optional[int] = None
    columns: List[TableColumnSchema] = Field(default_factory=list)
    primary_keys: List[str] = Field(default_factory=list)
    foreign_keys: List[TableForeignKeySchema] = Field(default_factory=list)
    indexes: List[TableIndexSchema] = Field(default_factory=list)
    constraints: List[TableConstraintSchema] = Field(default_factory=list)
    ddl: Optional[str] = None


class ExecuteSqlQueryRequest(BaseModel):
    query_text: str = Field(..., min_length=1, max_length=200000)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=100, ge=1, le=500)
    max_rows: int = Field(default=1000, ge=1, le=5000)
    timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    confirm_destructive: bool = False


class FormatSqlRequest(BaseModel):
    query_text: str = Field(default="", max_length=200000)


class FormatSqlResponse(BaseModel):
    formatted_sql: str


class QueryColumnSchema(BaseModel):
    name: str
    data_type: Optional[str] = None


class ExecuteSqlQueryResponse(BaseModel):
    connection_id: int
    status: str  # success
    primary_verb: str
    has_result_set: bool
    columns: List[QueryColumnSchema] = Field(default_factory=list)
    rows: List[List[Any]] = Field(default_factory=list)
    total_rows: int
    page: int
    page_size: int
    total_pages: int
    affected_rows: Optional[int] = None
    truncated: bool = False
    duration_ms: float
    history_id: Optional[int] = None


class DatabaseHistorySchema(BaseModel):
    id: int
    connection_id: int
    connection_name: Optional[str] = None
    query_text: str
    execution_status: str
    execution_duration: float
    returned_row_count: int
    error_summary: Optional[str] = None
    executed_at: datetime


class SavedQueryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    query_text: str = Field(..., min_length=1, max_length=200000)
    connection_id: Optional[int] = None
    folder_name: str = Field(default="General", min_length=1, max_length=120)


class SavedQueryUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    query_text: Optional[str] = Field(default=None, min_length=1, max_length=200000)
    connection_id: Optional[int] = None
    folder_name: Optional[str] = Field(default=None, min_length=1, max_length=120)


class SavedQuerySchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    query_text: str
    connection_id: Optional[int] = None
    connection_name: Optional[str] = None
    folder_name: str
    created_at: datetime
    updated_at: datetime
