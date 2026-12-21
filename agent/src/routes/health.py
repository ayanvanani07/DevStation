"""System health and version HTTP routes."""

from fastapi import APIRouter

from src.schema.system import HealthResponse, VersionResponse
from src.services.health_service import get_health_status, get_version_info

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="Agent health check")
async def read_health() -> HealthResponse:
    """Return live agent health, SQLite status, and host diagnostics."""
    return get_health_status()


@router.get("/version", response_model=VersionResponse, summary="Agent version metadata")
async def read_version() -> VersionResponse:
    """Return agent version, API prefixes, and runtime platform metadata."""
    return get_version_info()
