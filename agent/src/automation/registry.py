"""Registry of approved DevStation workflow action types (blocks arbitrary code/module names)."""

from __future__ import annotations

from typing import Dict, List

from src.automation.actions import (
    ActionMetadata,
    ApiExecuteSavedRequestAction,
    CommandRunPresetAction,
    DockerComposeAction,
    DockerContainerInspectAction,
    DockerStatusAction,
    EnvironmentCheckToolsAction,
    GitCommitAction,
    GitFetchAction,
    GitPullAction,
    GitStatusAction,
    HostingDeploymentStatusAction,
    HostingTriggerDeployAction,
    NotificationEmitAction,
    QualityRunCoverageAction,
    QualityRunLintAction,
    QualityRunProfileAction,
    QualityRunTestsAction,
    QualityRunTypecheckAction,
    WorkflowAction,
)


class WorkflowActionRegistry:
    """Central allowlisted catalog of DevStation step actions."""

    def __init__(self) -> None:
        self._actions: Dict[str, WorkflowAction] = {}

    def register(self, action: WorkflowAction) -> None:
        self._actions[action.metadata.action_type] = action

    def get(self, action_type: str) -> WorkflowAction:
        action = self._actions.get(action_type)
        if action is None:
            raise KeyError(f"Unregistered or unsupported workflow action_type '{action_type}'.")
        return action

    def is_registered(self, action_type: str) -> bool:
        return action_type in self._actions

    def list_metadata(self) -> List[ActionMetadata]:
        return sorted(
            (a.metadata for a in self._actions.values()),
            key=lambda m: (m.category, m.action_type),
        )


def build_default_action_registry() -> WorkflowActionRegistry:
    reg = WorkflowActionRegistry()
    for action in (
        EnvironmentCheckToolsAction(),
        CommandRunPresetAction(),
        GitStatusAction(),
        GitFetchAction(),
        GitPullAction(),
        GitCommitAction(),
        ApiExecuteSavedRequestAction(),
        DockerStatusAction(),
        DockerContainerInspectAction(),
        DockerComposeAction(),
        QualityRunTestsAction(),
        QualityRunLintAction(),
        QualityRunTypecheckAction(),
        QualityRunCoverageAction(),
        QualityRunProfileAction(),
        HostingDeploymentStatusAction(),
        HostingTriggerDeployAction(),
        NotificationEmitAction(),
    ):
        reg.register(action)
    return reg


action_registry = build_default_action_registry()
