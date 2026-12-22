import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { AppShell } from './components/layout/AppShell';
import { useAgentStatus } from './hooks/useAgentStatus';
import { APIWorkbenchPage } from './pages/APIWorkbench/APIWorkbench';
import { CollectionsPage } from './pages/APIWorkbench/Collections';
import { EnvironmentsPage } from './pages/APIWorkbench/Environments';
import { HistoryPage } from './pages/APIWorkbench/History';
import { ImportExportPage } from './pages/APIWorkbench/ImportExport';
import { DatabasesDashboardPage } from './pages/Databases/DatabasesDashboard';
import { DatabaseWorkspacePage } from './pages/Databases/DatabaseWorkspace';
import { EnvironmentPage } from './pages/Environment/Environment';
import { ComposePage } from './pages/Docker/Compose';
import { ContainerDetailPage } from './pages/Docker/ContainerDetail';
import { ContainersPage } from './pages/Docker/Containers';
import { DockerDashboardPage } from './pages/Docker/DockerDashboard';
import { ImagesPage } from './pages/Docker/Images';
import { NetworksPage } from './pages/Docker/Networks';
import { VolumesPage } from './pages/Docker/Volumes';
import { DeploymentDetailPage } from './pages/Hosting/DeploymentDetail';
import { DeploymentsPage } from './pages/Hosting/Deployments';
import { HostedProjectDetailPage } from './pages/Hosting/HostedProjectDetail';
import { HostedProjectsPage } from './pages/Hosting/HostedProjects';
import { HostingDashboardPage } from './pages/Hosting/HostingDashboard';
import { HostingProvidersPage } from './pages/Hosting/HostingProviders';
import { GitBranchesPage } from './pages/Git/GitBranches';
import { GitChangesPage } from './pages/Git/GitChanges';
import { GitHistoryPage } from './pages/Git/GitHistory';
import { GitOverviewPage } from './pages/Git/GitOverview';
import { GitRemotesPage } from './pages/Git/GitRemotes';
import { GitRepositoryPage } from './pages/Git/GitRepository';
import { GitTagsPage } from './pages/Git/GitTags';
import { ModulePlaceholderPage } from './pages/ModulePlaceholderPage';
import { OverviewPage } from './pages/OverviewPage';
import { ProjectDetailsPage } from './pages/Projects/ProjectDetails';
import { ProjectsPage } from './pages/Projects/Projects';
import { ApiDocumentationViewerPage } from './pages/Documentation/ApiDocumentationViewer';
import { DocumentationDashboardPage } from './pages/Documentation/DocumentationDashboard';
import { DocumentationExplorerPage } from './pages/Documentation/DocumentationExplorer';
import { DocumentationGeneratorPage } from './pages/Documentation/DocumentationGenerator';
import { DocumentationViewerPage } from './pages/Documentation/DocumentationViewer';
import { MarkdownEditorPage } from './pages/Documentation/MarkdownEditor';
import { AnalysisWorkspacePage } from './pages/Quality/AnalysisWorkspace';
import { CoverageWorkspacePage } from './pages/Quality/CoverageWorkspace';
import { ProjectQualityPage } from './pages/Quality/ProjectQuality';
import { ApprovalsPage } from './pages/Automation/Approvals';
import { AutomationDashboardPage } from './pages/Automation/AutomationDashboard';
import { ExecutionsPage } from './pages/Automation/Executions';
import { TemplatesPage } from './pages/Automation/Templates';
import { WorkflowBuilderPage } from './pages/Automation/WorkflowBuilder';
import { WorkflowsListPage } from './pages/Automation/WorkflowsList';
import { QualityDashboardPage } from './pages/Quality/QualityDashboard';
import { QualityProfilesPage } from './pages/Quality/QualityProfiles';
import { TestsWorkspacePage } from './pages/Quality/TestsWorkspace';
import { SnippetsManagerPage } from './pages/Snippets/SnippetsManager';
import { SettingsPage } from './pages/Settings';
import { AssistantWorkspacePage } from './pages/Assistant/AssistantWorkspace';
import { ProvidersPage as AIProvidersPage } from './pages/Assistant/ProvidersPage';
import { HistoryUsagePage as AIHistoryUsagePage } from './pages/Assistant/HistoryUsagePage';
import { AssistantSettingsPage } from './pages/Assistant/AssistantSettingsPage';
import { TasksPage as AITasksPage } from './pages/Assistant/TasksPage';
import { ModelsHardwarePage as AIModelsHardwarePage } from './pages/Assistant/ModelsHardwarePage';
import { ToolsBrowserMCPPage as AIToolsBrowserMCPPage } from './pages/Assistant/ToolsBrowserMCPPage';
import { PermissionsMemoryPage as AIPermissionsMemoryPage } from './pages/Assistant/PermissionsMemoryPage';
import { DeveloperUtilityPage } from './pages/Utilities/DeveloperUtilityPage';
import {
  ActivityTimeline,
  AlertsPage,
  DockerMonitor,
  MonitoringDashboard,
  MonitoringSettings,
  ProcessMonitor,
  ServerMonitor,
  SystemMonitor,
} from './pages/Monitoring';
import { EncodingUtilityPage } from './pages/Utilities/EncodingUtilityPage';
import { JsonUtilityPage } from './pages/Utilities/JsonUtilityPage';
import { SecurityUtilityPage } from './pages/Utilities/SecurityUtilityPage';
import { TextUtilityPage } from './pages/Utilities/TextUtilityPage';
import { UtilitiesOverviewPage } from './pages/Utilities/UtilitiesOverview';
import { YamlUtilityPage } from './pages/Utilities/YamlUtilityPage';
import { TerminalWorkspacePage } from './pages/Terminal/TerminalWorkspace';
import { ServersDashboardPage } from './pages/Servers/ServersDashboard';
import { ServerDetailsPage } from './pages/Servers/ServerDetails';
import { ServerGroupsPage } from './pages/Servers/ServerGroupsPage';
import { PortsPage } from './pages/ProcessesPorts/PortsPage';
import { ProcessesPage } from './pages/ProcessesPorts/ProcessesPage';
import { WorkspaceDetailsPage } from './pages/Workspaces/WorkspaceDetails';
import { WorkspacesPage } from './pages/Workspaces/Workspaces';
import { ALL_NAV_ITEMS } from './routes/navigation';

export function DevStationRoutes({ agentState }) {
  const plannedItems = ALL_NAV_ITEMS.filter(
    (item) =>
      item.path !== '/' &&
      item.path !== '/projects' &&
      item.path !== '/workspaces' &&
      item.path !== '/environment' &&
      item.path !== '/terminal' &&
      item.path !== '/servers' &&
      item.path !== '/ports' &&
      item.path !== '/processes' &&
      item.path !== '/git' &&
      item.path !== '/api-workbench' &&
      item.path !== '/databases' &&
      item.path !== '/hosting' &&
      item.path !== '/docker' &&
      item.path !== '/quality' &&
      item.path !== '/documentation' &&
      item.path !== '/utilities' &&
      item.path !== '/automation' &&
      item.path !== '/monitoring' &&
      item.path !== '/activity' &&
      item.path !== '/assistant' &&
      item.path !== '/settings'
  );

  return (
    <AppShell agentState={agentState}>
      <Routes>
        <Route path="/" element={<OverviewPage agentState={agentState} />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<ProjectDetailsPage />} />
        <Route path="/workspaces" element={<WorkspacesPage />} />
        <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailsPage />} />
        <Route path="/environment" element={<EnvironmentPage />} />
        <Route path="/environments" element={<Navigate to="/environment" replace />} />
        <Route path="/terminal" element={<TerminalWorkspacePage />} />
        <Route path="/terminal/:sessionId" element={<TerminalWorkspacePage />} />
        <Route path="/servers" element={<ServersDashboardPage />} />
        <Route path="/servers/:serverId" element={<ServerDetailsPage />} />
        <Route path="/server-groups" element={<ServerGroupsPage />} />
        <Route path="/ports" element={<PortsPage />} />
        <Route path="/processes" element={<ProcessesPage />} />
        <Route path="/git" element={<GitOverviewPage />} />
        <Route path="/git/repositories" element={<GitOverviewPage />} />
        <Route path="/git/repositories/:repositoryId" element={<GitRepositoryPage />} />
        <Route path="/git/repositories/:repositoryId/changes" element={<GitChangesPage />} />
        <Route path="/git/repositories/:repositoryId/history" element={<GitHistoryPage />} />
        <Route path="/git/repositories/:repositoryId/branches" element={<GitBranchesPage />} />
        <Route path="/git/repositories/:repositoryId/remotes" element={<GitRemotesPage />} />
        <Route path="/git/repositories/:repositoryId/tags" element={<GitTagsPage />} />
        <Route path="/git/:repositoryId" element={<GitRepositoryPage />} />
        <Route path="/git/:repositoryId/changes" element={<GitChangesPage />} />
        <Route path="/git/:repositoryId/history" element={<GitHistoryPage />} />
        <Route path="/git/:repositoryId/branches" element={<GitBranchesPage />} />
        <Route path="/git/:repositoryId/remotes" element={<GitRemotesPage />} />
        <Route path="/git/:repositoryId/tags" element={<GitTagsPage />} />
        <Route path="/api-workbench" element={<APIWorkbenchPage />} />
        <Route path="/api-workbench/collections" element={<CollectionsPage />} />
        <Route path="/api-workbench/collections/:collectionId" element={<CollectionsPage />} />
        <Route path="/api-workbench/requests/:requestId" element={<APIWorkbenchPage />} />
        <Route path="/api-workbench/environments" element={<EnvironmentsPage />} />
        <Route path="/api-workbench/history" element={<HistoryPage />} />
        <Route path="/api-workbench/import-export" element={<ImportExportPage />} />
        <Route path="/databases" element={<DatabasesDashboardPage />} />
        <Route path="/databases/:connectionId" element={<DatabaseWorkspacePage />} />
        <Route path="/databases/:connectionId/query" element={<DatabaseWorkspacePage />} />
        <Route path="/hosting" element={<HostingDashboardPage />} />
        <Route path="/hosting/providers" element={<HostingProvidersPage />} />
        <Route path="/hosting/projects" element={<HostedProjectsPage />} />
        <Route path="/hosting/projects/:projectId" element={<HostedProjectDetailPage />} />
        <Route path="/hosting/deployments" element={<DeploymentsPage />} />
        <Route path="/hosting/deployments/:deploymentId" element={<DeploymentDetailPage />} />
        <Route path="/deployments" element={<Navigate to="/hosting" replace />} />
        <Route path="/docker" element={<DockerDashboardPage />} />
        <Route path="/docker/containers" element={<ContainersPage />} />
        <Route path="/docker/containers/:containerId" element={<ContainerDetailPage />} />
        <Route path="/docker/images" element={<ImagesPage />} />
        <Route path="/docker/volumes" element={<VolumesPage />} />
        <Route path="/docker/networks" element={<NetworksPage />} />
        <Route path="/docker/compose" element={<ComposePage />} />
        <Route path="/docker/compose/:projectId" element={<ComposePage />} />
        <Route path="/quality" element={<QualityDashboardPage />} />
        <Route path="/quality/projects" element={<ProjectQualityPage />} />
        <Route path="/quality/projects/:projectId" element={<ProjectQualityPage />} />
        <Route path="/quality/tests" element={<TestsWorkspacePage />} />
        <Route path="/quality/tests/:runId" element={<TestsWorkspacePage />} />
        <Route path="/quality/coverage" element={<CoverageWorkspacePage />} />
        <Route path="/quality/analysis" element={<AnalysisWorkspacePage />} />
        <Route path="/quality/profiles" element={<QualityProfilesPage />} />
        <Route path="/testing" element={<Navigate to="/quality" replace />} />
        <Route path="/documentation" element={<DocumentationDashboardPage />} />
        <Route path="/documentation/projects" element={<DocumentationExplorerPage />} />
        <Route path="/documentation/projects/:projectId" element={<DocumentationExplorerPage />} />
        <Route path="/documentation/viewer" element={<DocumentationViewerPage />} />
        <Route path="/documentation/editor" element={<MarkdownEditorPage />} />
        <Route path="/documentation/generator" element={<DocumentationGeneratorPage />} />
        <Route path="/documentation/api" element={<ApiDocumentationViewerPage />} />
        <Route path="/docs" element={<Navigate to="/documentation" replace />} />
        <Route path="/snippets" element={<SnippetsManagerPage />} />
        <Route path="/snippets/:snippetId" element={<SnippetsManagerPage />} />
        <Route path="/utilities" element={<UtilitiesOverviewPage />} />
        <Route path="/utilities/json" element={<JsonUtilityPage />} />
        <Route path="/utilities/yaml" element={<YamlUtilityPage />} />
        <Route path="/utilities/encoding" element={<EncodingUtilityPage />} />
        <Route path="/utilities/text" element={<TextUtilityPage />} />
        <Route path="/utilities/security" element={<SecurityUtilityPage />} />
        <Route path="/utilities/developer" element={<DeveloperUtilityPage />} />
        <Route path="/automation" element={<AutomationDashboardPage />} />
        <Route path="/automation/workflows" element={<WorkflowsListPage />} />
        <Route path="/automation/workflows/new" element={<WorkflowBuilderPage />} />
        <Route path="/automation/workflows/:workflowId" element={<WorkflowBuilderPage />} />
        <Route path="/automation/executions" element={<ExecutionsPage />} />
        <Route path="/automation/executions/:executionId" element={<ExecutionsPage />} />
        <Route path="/automation/templates" element={<TemplatesPage />} />
        <Route path="/automation/approvals" element={<ApprovalsPage />} />
        <Route path="/monitoring" element={<MonitoringDashboard />} />
        <Route path="/monitoring/system" element={<SystemMonitor />} />
        <Route path="/monitoring/processes" element={<ProcessMonitor />} />
        <Route path="/monitoring/servers" element={<ServerMonitor />} />
        <Route path="/monitoring/docker" element={<DockerMonitor />} />
        <Route path="/monitoring/activity" element={<ActivityTimeline />} />
        <Route path="/monitoring/alerts" element={<AlertsPage />} />
        <Route path="/monitoring/settings" element={<MonitoringSettings />} />
        <Route path="/activity" element={<ActivityTimeline />} />
        <Route path="/assistant" element={<AssistantWorkspacePage />} />
        <Route path="/assistant/chat/:conversationId" element={<AssistantWorkspacePage />} />
        <Route path="/assistant/tasks" element={<AITasksPage />} />
        <Route path="/assistant/providers" element={<AIProvidersPage />} />
        <Route path="/assistant/models" element={<AIModelsHardwarePage />} />
        <Route path="/assistant/tools" element={<AIToolsBrowserMCPPage />} />
        <Route path="/assistant/permissions" element={<AIPermissionsMemoryPage />} />
        <Route path="/assistant/history" element={<AIHistoryUsagePage />} />
        <Route path="/assistant/settings" element={<AssistantSettingsPage />} />
        <Route path="/settings" element={<SettingsPage agentState={agentState} />} />
        {plannedItems.map((item) => (
          <Route
            key={item.id}
            path={item.path}
            element={<ModulePlaceholderPage module={item} />}
          />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

function App() {
  const agentState = useAgentStatus();

  return (
    <ErrorBoundary>
      <HashRouter>
        <DevStationRoutes agentState={agentState} />
      </HashRouter>
    </ErrorBoundary>
  );
}

export default App;
