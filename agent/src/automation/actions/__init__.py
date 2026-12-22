"""Registered workflow actions package."""

from src.automation.actions.api import ApiExecuteSavedRequestAction
from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.actions.command import CommandRunPresetAction
from src.automation.actions.docker import (
    DockerComposeAction,
    DockerContainerInspectAction,
    DockerStatusAction,
)
from src.automation.actions.environment import EnvironmentCheckToolsAction
from src.automation.actions.git import (
    GitCommitAction,
    GitFetchAction,
    GitPullAction,
    GitStatusAction,
)
from src.automation.actions.hosting import (
    HostingDeploymentStatusAction,
    HostingTriggerDeployAction,
)
from src.automation.actions.notification import NotificationEmitAction
from src.automation.actions.quality import (
    QualityRunCoverageAction,
    QualityRunLintAction,
    QualityRunProfileAction,
    QualityRunTestsAction,
    QualityRunTypecheckAction,
)

__all__ = [
    "ActionExecutionResult",
    "ActionMetadata",
    "ApiExecuteSavedRequestAction",
    "CommandRunPresetAction",
    "DockerComposeAction",
    "DockerContainerInspectAction",
    "DockerStatusAction",
    "EnvironmentCheckToolsAction",
    "GitCommitAction",
    "GitFetchAction",
    "GitPullAction",
    "GitStatusAction",
    "HostingDeploymentStatusAction",
    "HostingTriggerDeployAction",
    "NotificationEmitAction",
    "QualityRunCoverageAction",
    "QualityRunLintAction",
    "QualityRunProfileAction",
    "QualityRunTestsAction",
    "QualityRunTypecheckAction",
    "WorkflowAction",
]
