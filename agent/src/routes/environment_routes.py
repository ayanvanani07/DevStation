"""HTTP routes for the Development Environment Manager (/api/v1/environment)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.environment_schema import (
    EnvironmentDiagnosticSchema,
    EnvironmentOverviewResponse,
    EnvironmentSummarySchema,
    EnvironmentSystemSchema,
    NodeVersionsResponse,
    PythonInterpretersResponse,
    ToolStatusSchema,
)
from src.services.environment_service import environment_service, get_system_environment

router = APIRouter(prefix="/environment", tags=["environment"])


@router.get("", response_model=EnvironmentOverviewResponse, summary="Get environment overview")
async def read_environment() -> EnvironmentOverviewResponse:
    return environment_service.scan(force=False)


@router.get("/summary", response_model=EnvironmentSummarySchema, summary="Get environment summary")
async def read_environment_summary() -> EnvironmentSummarySchema:
    return environment_service.get_summary(force=False)


@router.get("/tools", response_model=List[ToolStatusSchema], summary="List detected tools")
async def list_environment_tools(
    category: Optional[str] = Query(default=None),
    health: Optional[str] = Query(default=None),
    installed: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> List[ToolStatusSchema]:
    return environment_service.list_tools(
        category=category,
        health=health,
        installed=installed,
        search=search,
        force=False,
    )


@router.get("/tools/{tool_id}", response_model=ToolStatusSchema, summary="Inspect single tool")
async def read_environment_tool(
    tool_id: str,
    refresh: bool = Query(default=False),
) -> ToolStatusSchema:
    return environment_service.get_tool(tool_id, refresh=refresh)


@router.post("/scan", response_model=EnvironmentOverviewResponse, summary="Run fresh environment scan")
async def trigger_environment_scan() -> EnvironmentOverviewResponse:
    return environment_service.scan(force=True)


@router.get(
    "/diagnostics",
    response_model=List[EnvironmentDiagnosticSchema],
    summary="List environment warnings and missing tool diagnostics",
)
async def read_environment_diagnostics() -> List[EnvironmentDiagnosticSchema]:
    return environment_service.get_diagnostics(force=False)


@router.get(
    "/python/interpreters",
    response_model=PythonInterpretersResponse,
    summary="List discovered Python interpreters and project virtual environments",
)
async def read_python_interpreters(db: Session = Depends(get_db)) -> PythonInterpretersResponse:
    return environment_service.get_python_interpreters(db)


@router.get(
    "/node/versions",
    response_model=NodeVersionsResponse,
    summary="Inspect Node.js installations and version managers",
)
async def read_node_versions() -> NodeVersionsResponse:
    return environment_service.get_node_versions()


@router.get("/system", response_model=EnvironmentSystemSchema, summary="Get host runtime metadata")
async def read_environment_system() -> EnvironmentSystemSchema:
    return get_system_environment()
