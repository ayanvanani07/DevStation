"""HTTP routes for Phase 8 Hosting & Deployment Management."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from database.connection import get_db
from src.models.activity import Activity
from src.schema.hosting_schema import (
    CancelDeploymentRequest,
    DeploymentDetailSchema,
    DeploymentLogsResponse,
    DeploymentSummarySchema,
    HostedEnvVarCreateRequest,
    HostedEnvVarSchema,
    HostedEnvVarUpdateRequest,
    HostedProjectImportRequest,
    HostedProjectSchema,
    HostedProjectUpdateRequest,
    HostingConnectionCreateRequest,
    HostingConnectionSchema,
    HostingConnectionUpdateRequest,
    HostingSyncResponse,
    ProviderCapabilitiesSchema,
    TriggerDeploymentRequest,
)
from src.schema.project import ProjectActivitySchema
from src.services import (
    deployment_service,
    hosting_connection_service,
    hosting_project_service,
)

router = APIRouter(prefix="/hosting", tags=["hosting"])


# ---------------------------------------------------------------------------
# Providers, Connections & Synchronization
# ---------------------------------------------------------------------------


@router.get(
    "/providers",
    response_model=List[ProviderCapabilitiesSchema],
    summary="List supported hosting providers and capability matrices",
)
def list_supported_providers() -> List[ProviderCapabilitiesSchema]:
    return hosting_connection_service.get_supported_providers()


@router.get(
    "/connections",
    response_model=List[HostingConnectionSchema],
    summary="List saved hosting provider connections",
)
def list_connections(db: Session = Depends(get_db)) -> List[HostingConnectionSchema]:
    return hosting_connection_service.list_connections(db)


@router.post(
    "/connections",
    response_model=HostingConnectionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Connect and save a hosting provider account",
)
def create_connection(
    payload: HostingConnectionCreateRequest, db: Session = Depends(get_db)
) -> HostingConnectionSchema:
    return hosting_connection_service.create_connection(db, payload)


@router.get(
    "/connections/{connection_id}",
    response_model=HostingConnectionSchema,
    summary="Get hosting connection details",
)
def get_connection(
    connection_id: int, db: Session = Depends(get_db)
) -> HostingConnectionSchema:
    return hosting_connection_service.get_connection(db, connection_id)


@router.patch(
    "/connections/{connection_id}",
    response_model=HostingConnectionSchema,
    summary="Update, disconnect, or reconnect hosting account",
)
def update_connection(
    connection_id: int,
    payload: HostingConnectionUpdateRequest,
    db: Session = Depends(get_db),
) -> HostingConnectionSchema:
    return hosting_connection_service.update_connection(db, connection_id, payload)


@router.delete("/connections/{connection_id}", summary="Delete saved hosting integration")
def delete_connection(connection_id: int, db: Session = Depends(get_db)) -> dict:
    return hosting_connection_service.delete_connection(db, connection_id)


@router.post(
    "/connections/{connection_id}/test",
    response_model=HostingConnectionSchema,
    summary="Test hosting provider authentication",
)
def test_connection(
    connection_id: int, db: Session = Depends(get_db)
) -> HostingConnectionSchema:
    return hosting_connection_service.test_connection(db, connection_id)


@router.post(
    "/connections/{connection_id}/sync",
    response_model=HostingSyncResponse,
    summary="Synchronize remote projects from provider account",
)
def sync_connection(
    connection_id: int, db: Session = Depends(get_db)
) -> HostingSyncResponse:
    return hosting_connection_service.sync_connection(db, connection_id)


# ---------------------------------------------------------------------------
# Hosted Projects
# ---------------------------------------------------------------------------


@router.get(
    "/projects",
    response_model=List[HostedProjectSchema],
    summary="List registered hosted projects",
)
def list_hosted_projects(
    provider: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[HostedProjectSchema]:
    return hosting_project_service.list_hosted_projects(
        db, provider=provider, search=search
    )


@router.post(
    "/projects/import",
    response_model=List[HostedProjectSchema],
    status_code=status.HTTP_201_CREATED,
    summary="Import remote projects from a connected provider account",
)
def import_hosted_projects(
    payload: HostedProjectImportRequest, db: Session = Depends(get_db)
) -> List[HostedProjectSchema]:
    return hosting_project_service.import_hosted_projects(db, payload)


@router.get(
    "/projects/{project_id}",
    response_model=HostedProjectSchema,
    summary="Get hosted project details",
)
def get_hosted_project(
    project_id: int, db: Session = Depends(get_db)
) -> HostedProjectSchema:
    return hosting_project_service.get_hosted_project(db, project_id)


@router.patch(
    "/projects/{project_id}",
    response_model=HostedProjectSchema,
    summary="Update local project linkage or provider build configuration",
)
def update_hosted_project(
    project_id: int,
    payload: HostedProjectUpdateRequest,
    db: Session = Depends(get_db),
) -> HostedProjectSchema:
    return hosting_project_service.update_hosted_project(db, project_id, payload)


@router.delete(
    "/projects/{project_id}",
    summary="Unlink hosted project from DevStation (never deletes remote site)",
)
def delete_hosted_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return hosting_project_service.delete_hosted_project(db, project_id)


@router.post(
    "/projects/{project_id}/sync",
    response_model=HostedProjectSchema,
    summary="Refresh hosted project configuration and deployments",
)
def sync_hosted_project(
    project_id: int, db: Session = Depends(get_db)
) -> HostedProjectSchema:
    return hosting_project_service.sync_hosted_project(db, project_id)


# ---------------------------------------------------------------------------
# Deployments & Logs
# ---------------------------------------------------------------------------


@router.get(
    "/deployments",
    response_model=List[DeploymentSummarySchema],
    summary="List synchronized and triggered deployments",
)
def list_deployments(
    provider: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    environment: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> List[DeploymentSummarySchema]:
    return deployment_service.list_deployments(
        db,
        provider=provider,
        project_id=project_id,
        environment=environment,
        status=status_filter,
        search=search,
        limit=limit,
    )


@router.get(
    "/deployments/{deployment_id}",
    response_model=DeploymentDetailSchema,
    summary="Get deployment details and provider capabilities",
)
def get_deployment_detail(
    deployment_id: int, db: Session = Depends(get_db)
) -> DeploymentDetailSchema:
    return deployment_service.get_deployment_detail(db, deployment_id)


@router.post(
    "/projects/{project_id}/deployments",
    response_model=DeploymentDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger a confirmed deployment for a hosted project",
)
def trigger_deployment(
    project_id: int,
    payload: TriggerDeploymentRequest,
    db: Session = Depends(get_db),
) -> DeploymentDetailSchema:
    return deployment_service.trigger_deployment(db, project_id, payload)


@router.post(
    "/deployments/{deployment_id}/refresh",
    response_model=DeploymentDetailSchema,
    summary="Refresh deployment status from hosting provider",
)
def refresh_deployment(
    deployment_id: int, db: Session = Depends(get_db)
) -> DeploymentDetailSchema:
    return deployment_service.refresh_deployment(db, deployment_id)


@router.post(
    "/deployments/{deployment_id}/cancel",
    response_model=DeploymentDetailSchema,
    summary="Cancel an active deployment when supported by provider",
)
def cancel_deployment(
    deployment_id: int,
    payload: CancelDeploymentRequest,
    db: Session = Depends(get_db),
) -> DeploymentDetailSchema:
    return deployment_service.cancel_deployment(db, deployment_id, payload)


@router.get(
    "/deployments/{deployment_id}/logs",
    response_model=DeploymentLogsResponse,
    summary="Retrieve deployment build/execution log lines",
)
def get_deployment_logs(
    deployment_id: int, db: Session = Depends(get_db)
) -> DeploymentLogsResponse:
    return deployment_service.get_deployment_logs(db, deployment_id)


# ---------------------------------------------------------------------------
# Provider Environment Variables
# ---------------------------------------------------------------------------


@router.get(
    "/projects/{project_id}/environment-variables",
    response_model=List[HostedEnvVarSchema],
    summary="List masked environment variables from hosting provider",
)
def list_env_vars(
    project_id: int, db: Session = Depends(get_db)
) -> List[HostedEnvVarSchema]:
    return deployment_service.list_env_vars(db, project_id)


@router.post(
    "/projects/{project_id}/environment-variables",
    response_model=HostedEnvVarSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create environment variable on hosting provider",
)
def create_env_var(
    project_id: int,
    payload: HostedEnvVarCreateRequest,
    db: Session = Depends(get_db),
) -> HostedEnvVarSchema:
    return deployment_service.create_env_var(db, project_id, payload)


@router.patch(
    "/environment-variables/{variable_id}",
    response_model=HostedEnvVarSchema,
    summary="Update or replace environment variable on hosting provider",
)
def update_env_var(
    variable_id: int,
    payload: HostedEnvVarUpdateRequest,
    db: Session = Depends(get_db),
) -> HostedEnvVarSchema:
    return deployment_service.update_env_var(db, variable_id, payload)


@router.delete(
    "/environment-variables/{variable_id}",
    summary="Delete environment variable from hosting provider",
)
def delete_env_var(
    variable_id: int, db: Session = Depends(get_db)
) -> dict:
    return deployment_service.delete_env_var(db, variable_id)


# ---------------------------------------------------------------------------
# Hosting Activity Feed
# ---------------------------------------------------------------------------


@router.get(
    "/activity",
    response_model=List[ProjectActivitySchema],
    summary="List recent real hosting and deployment activities",
)
def list_hosting_activity(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ProjectActivitySchema]:
    rows = db.scalars(
        select(Activity)
        .where(Activity.entity_type.in_(["hosting", "hosting_project", "deployment"]))
        .order_by(desc(Activity.created_at), desc(Activity.id))
        .limit(limit)
    ).all()
    return [
        ProjectActivitySchema(
            id=r.id,
            action=r.action,
            message=r.message,
            created_at=r.created_at,
        )
        for r in rows
    ]
