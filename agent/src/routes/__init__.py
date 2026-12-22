"""API v1 router registration."""

from fastapi import APIRouter

from src.routes.ai_routes import router as ai_router
from src.routes.api_collection_routes import router as api_collection_router
from src.routes.api_environment_routes import router as api_environment_router
from src.routes.api_history_routes import router as api_history_router
from src.routes.api_workbench_routes import router as api_workbench_router
from src.routes.auth import router as auth_router
from src.routes.automation import router as automation_router
from src.routes.databases import router as databases_router
from src.routes.docker import router as docker_router
from src.routes.documentation import router as documentation_router
from src.routes.environment_routes import router as environment_router
from src.routes.git_routes import router as git_router
from src.routes.health import router as health_router
from src.routes.hosting import router as hosting_router
from src.routes.monitoring import router as monitoring_router
from src.routes.pairing import router as pairing_router
from src.routes.ports_processes import router as ports_processes_router
from src.routes.projects import router as projects_router
from src.routes.quality import router as quality_router
from src.routes.security import router as security_router
from src.routes.servers import router as servers_router
from src.routes.snippets import router as snippets_router
from src.routes.system_ops import router as system_ops_router
from src.routes.terminal import router as terminal_router
from src.routes.utilities import router as utilities_router
from src.routes.workspaces import router as workspaces_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["system"])
api_router.include_router(projects_router)
api_router.include_router(workspaces_router)
api_router.include_router(environment_router)
api_router.include_router(terminal_router)
api_router.include_router(servers_router)
api_router.include_router(ports_processes_router)
api_router.include_router(git_router)
api_router.include_router(api_workbench_router)
api_router.include_router(api_collection_router)
api_router.include_router(api_environment_router)
api_router.include_router(api_history_router)
api_router.include_router(databases_router)
api_router.include_router(hosting_router)
api_router.include_router(docker_router)
api_router.include_router(quality_router)
api_router.include_router(documentation_router)
api_router.include_router(snippets_router)
api_router.include_router(utilities_router)
api_router.include_router(automation_router)
api_router.include_router(monitoring_router)
api_router.include_router(pairing_router)
api_router.include_router(auth_router)
api_router.include_router(security_router)
api_router.include_router(system_ops_router)
api_router.include_router(ai_router)
