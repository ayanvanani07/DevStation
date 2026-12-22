"""SQLAlchemy models package."""

from src.models.activity import Activity
from src.models.ai_assistant import (
    AIApprovalRequest,
    AIConversation,
    AIMessage,
    AIProviderConfig,
    AISettings,
    AIUsageRecord,
)
from src.models.api_workbench import (
    ApiCollection,
    ApiEnvironment,
    ApiEnvironmentVariable,
    ApiFolder,
    ApiRequestHistory,
    ApiSavedRequest,
    ApiSecret,
)
from src.models.automation import (
    AutomationApproval,
    AutomationExecution,
    AutomationStep,
    AutomationStepExecution,
    AutomationTrigger,
    AutomationVariable,
    AutomationWorkflow,
)
from src.models.database_manager import (
    DatabaseConnection,
    DatabaseQueryHistory,
    SavedQuery,
)
from src.models.documentation import (
    CodeSnippet,
    DocumentationHistory,
    DocumentationIndex,
    DocumentationTemplate,
)
from src.models.hosting import (
    Deployment,
    DeploymentLogReference,
    EnvironmentVariableReference,
    HostedProject,
    HostingConnection,
)
from src.models.monitoring import (
    ActivityEvent,
    MonitoringAlert,
    MonitoringPreference,
    SystemMetricSnapshot,
)
from src.models.project import Project, ProjectTechnology
from src.models.quality import (
    CoverageReport,
    QualityExecution,
    QualityFinding,
    QualityProfile,
    TestFinding,
    TestRun,
)
from src.models.repository import Repository
from src.models.security import (
    PairedDevice,
    PairedSession,
    PairingChallenge,
    SystemBackupRecord,
)
from src.models.system import AgentSession, AppSetting
from src.models.terminal_server import (
    CommandPreset,
    LocalServer,
    ServerGroup,
    ServerGroupMember,
    ServerLogMetadata,
    TerminalCommandHistory,
    TerminalProfile,
    TerminalSession,
)
from src.models.workspace import Workspace, WorkspaceProject

__all__ = [
    "Activity",
    "ActivityEvent",
    "AIApprovalRequest",
    "AIConversation",
    "AIMessage",
    "AIProviderConfig",
    "AISettings",
    "AIUsageRecord",
    "AgentSession",
    "ApiCollection",
    "ApiEnvironment",
    "ApiEnvironmentVariable",
    "ApiFolder",
    "ApiRequestHistory",
    "ApiSavedRequest",
    "ApiSecret",
    "AppSetting",
    "AutomationApproval",
    "AutomationExecution",
    "AutomationStep",
    "AutomationStepExecution",
    "AutomationTrigger",
    "AutomationVariable",
    "AutomationWorkflow",
    "CodeSnippet",
    "CommandPreset",
    "CoverageReport",
    "DatabaseConnection",
    "DatabaseQueryHistory",
    "Deployment",
    "DeploymentLogReference",
    "DocumentationHistory",
    "DocumentationIndex",
    "DocumentationTemplate",
    "EnvironmentVariableReference",
    "HostedProject",
    "HostingConnection",
    "LocalServer",
    "MonitoringAlert",
    "MonitoringPreference",
    "PairedDevice",
    "PairedSession",
    "PairingChallenge",
    "Project",
    "ProjectTechnology",
    "QualityExecution",
    "QualityFinding",
    "QualityProfile",
    "SavedQuery",
    "Repository",
    "ServerGroup",
    "ServerGroupMember",
    "ServerLogMetadata",
    "SystemBackupRecord",
    "SystemMetricSnapshot",
    "TerminalCommandHistory",
    "TerminalProfile",
    "TerminalSession",
    "TestFinding",
    "TestRun",
    "Workspace",
    "WorkspaceProject",
]
