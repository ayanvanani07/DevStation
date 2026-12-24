import { Suspense, lazy } from 'react';
import { BrowserRouter, HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { AppShell } from './components/layout/AppShell';
import { LoadingSkeleton } from './components/ui/LoadingSkeleton';
import { useAgentStatus } from './hooks/useAgentStatus';
import {
  DevStationMotionProvider,
  ToastProvider,
  TopProgressBar,
  WebsiteIntroCoordinator,
} from './motion';
import { ModulePlaceholderPage } from './pages/ModulePlaceholderPage';
import { OverviewPage } from './pages/OverviewPage';
import { ALL_NAV_ITEMS } from './routes/navigation';

function lazyNamed(importer, exportName) {
  return lazy(() => importer().then((mod) => ({ default: mod[exportName] })));
}

const ShowcasePage = lazyNamed(() => import('./pages/Showcase/ShowcasePage'), 'ShowcasePage');
const APIWorkbenchPage = lazyNamed(() => import('./pages/APIWorkbench/APIWorkbench'), 'APIWorkbenchPage');
const CollectionsPage = lazyNamed(() => import('./pages/APIWorkbench/Collections'), 'CollectionsPage');
const EnvironmentsPage = lazyNamed(() => import('./pages/APIWorkbench/Environments'), 'EnvironmentsPage');
const HistoryPage = lazyNamed(() => import('./pages/APIWorkbench/History'), 'HistoryPage');
const ImportExportPage = lazyNamed(() => import('./pages/APIWorkbench/ImportExport'), 'ImportExportPage');
const DatabasesDashboardPage = lazyNamed(() => import('./pages/Databases/DatabasesDashboard'), 'DatabasesDashboardPage');
const DatabaseWorkspacePage = lazyNamed(() => import('./pages/Databases/DatabaseWorkspace'), 'DatabaseWorkspacePage');
const EnvironmentPage = lazyNamed(() => import('./pages/Environment/Environment'), 'EnvironmentPage');
const ComposePage = lazyNamed(() => import('./pages/Docker/Compose'), 'ComposePage');
const ContainerDetailPage = lazyNamed(() => import('./pages/Docker/ContainerDetail'), 'ContainerDetailPage');
const ContainersPage = lazyNamed(() => import('./pages/Docker/Containers'), 'ContainersPage');
const DockerDashboardPage = lazyNamed(() => import('./pages/Docker/DockerDashboard'), 'DockerDashboardPage');
const ImagesPage = lazyNamed(() => import('./pages/Docker/Images'), 'ImagesPage');
const NetworksPage = lazyNamed(() => import('./pages/Docker/Networks'), 'NetworksPage');
const VolumesPage = lazyNamed(() => import('./pages/Docker/Volumes'), 'VolumesPage');
const DeploymentDetailPage = lazyNamed(() => import('./pages/Hosting/DeploymentDetail'), 'DeploymentDetailPage');
const DeploymentsPage = lazyNamed(() => import('./pages/Hosting/Deployments'), 'DeploymentsPage');
const HostedProjectDetailPage = lazyNamed(() => import('./pages/Hosting/HostedProjectDetail'), 'HostedProjectDetailPage');
const HostedProjectsPage = lazyNamed(() => import('./pages/Hosting/HostedProjects'), 'HostedProjectsPage');
const HostingDashboardPage = lazyNamed(() => import('./pages/Hosting/HostingDashboard'), 'HostingDashboardPage');
const HostingProvidersPage = lazyNamed(() => import('./pages/Hosting/HostingProviders'), 'HostingProvidersPage');
const GitBranchesPage = lazyNamed(() => import('./pages/Git/GitBranches'), 'GitBranchesPage');
const GitChangesPage = lazyNamed(() => import('./pages/Git/GitChanges'), 'GitChangesPage');
const GitHistoryPage = lazyNamed(() => import('./pages/Git/GitHistory'), 'GitHistoryPage');
const GitOverviewPage = lazyNamed(() => import('./pages/Git/GitOverview'), 'GitOverviewPage');
const GitRemotesPage = lazyNamed(() => import('./pages/Git/GitRemotes'), 'GitRemotesPage');
const GitRepositoryPage = lazyNamed(() => import('./pages/Git/GitRepository'), 'GitRepositoryPage');
const GitTagsPage = lazyNamed(() => import('./pages/Git/GitTags'), 'GitTagsPage');
const ProjectDetailsPage = lazyNamed(() => import('./pages/Projects/ProjectDetails'), 'ProjectDetailsPage');
const ProjectsPage = lazyNamed(() => import('./pages/Projects/Projects'), 'ProjectsPage');
const ApiDocumentationViewerPage = lazyNamed(() => import('./pages/Documentation/ApiDocumentationViewer'), 'ApiDocumentationViewerPage');
const DocumentationDashboardPage = lazyNamed(() => import('./pages/Documentation/DocumentationDashboard'), 'DocumentationDashboardPage');
const DocumentationExplorerPage = lazyNamed(() => import('./pages/Documentation/DocumentationExplorer'), 'DocumentationExplorerPage');
const DocumentationGeneratorPage = lazyNamed(() => import('./pages/Documentation/DocumentationGenerator'), 'DocumentationGeneratorPage');
const DocumentationViewerPage = lazyNamed(() => import('./pages/Documentation/DocumentationViewer'), 'DocumentationViewerPage');
const MarkdownEditorPage = lazyNamed(() => import('./pages/Documentation/MarkdownEditor'), 'MarkdownEditorPage');
const AnalysisWorkspacePage = lazyNamed(() => import('./pages/Quality/AnalysisWorkspace'), 'AnalysisWorkspacePage');
const CoverageWorkspacePage = lazyNamed(() => import('./pages/Quality/CoverageWorkspace'), 'CoverageWorkspacePage');
const ProjectQualityPage = lazyNamed(() => import('./pages/Quality/ProjectQuality'), 'ProjectQualityPage');
const ApprovalsPage = lazyNamed(() => import('./pages/Automation/Approvals'), 'ApprovalsPage');
const AutomationDashboardPage = lazyNamed(() => import('./pages/Automation/AutomationDashboard'), 'AutomationDashboardPage');
const ExecutionsPage = lazyNamed(() => import('./pages/Automation/Executions'), 'ExecutionsPage');
const TemplatesPage = lazyNamed(() => import('./pages/Automation/Templates'), 'TemplatesPage');
const WorkflowBuilderPage = lazyNamed(() => import('./pages/Automation/WorkflowBuilder'), 'WorkflowBuilderPage');
const WorkflowsListPage = lazyNamed(() => import('./pages/Automation/WorkflowsList'), 'WorkflowsListPage');
const QualityDashboardPage = lazyNamed(() => import('./pages/Quality/QualityDashboard'), 'QualityDashboardPage');
const QualityProfilesPage = lazyNamed(() => import('./pages/Quality/QualityProfiles'), 'QualityProfilesPage');
const TestsWorkspacePage = lazyNamed(() => import('./pages/Quality/TestsWorkspace'), 'TestsWorkspacePage');
const SnippetsManagerPage = lazyNamed(() => import('./pages/Snippets/SnippetsManager'), 'SnippetsManagerPage');
const SettingsPage = lazyNamed(() => import('./pages/Settings'), 'SettingsPage');
const SystemOverviewPage = lazyNamed(() => import('./pages/System'), 'SystemOverviewPage');
const SystemCapabilitiesPage = lazyNamed(() => import('./pages/System'), 'CapabilitiesPage');
const SystemReleaseInfoPage = lazyNamed(() => import('./pages/System'), 'ReleaseInfoPage');
const AssistantWorkspacePage = lazyNamed(() => import('./pages/Assistant/AssistantWorkspace'), 'AssistantWorkspacePage');
const AIProvidersPage = lazyNamed(() => import('./pages/Assistant/ProvidersPage'), 'ProvidersPage');
const AIHistoryUsagePage = lazyNamed(() => import('./pages/Assistant/HistoryUsagePage'), 'HistoryUsagePage');
const AssistantSettingsPage = lazyNamed(() => import('./pages/Assistant/AssistantSettingsPage'), 'AssistantSettingsPage');
const AITasksPage = lazyNamed(() => import('./pages/Assistant/TasksPage'), 'TasksPage');
const AIModelsHardwarePage = lazyNamed(() => import('./pages/Assistant/ModelsHardwarePage'), 'ModelsHardwarePage');
const AIToolsBrowserMCPPage = lazyNamed(() => import('./pages/Assistant/ToolsBrowserMCPPage'), 'ToolsBrowserMCPPage');
const AIPermissionsMemoryPage = lazyNamed(() => import('./pages/Assistant/PermissionsMemoryPage'), 'PermissionsMemoryPage');
const DeveloperUtilityPage = lazyNamed(() => import('./pages/Utilities/DeveloperUtilityPage'), 'DeveloperUtilityPage');
const ActivityTimeline = lazyNamed(() => import('./pages/Monitoring'), 'ActivityTimeline');
const AlertsPage = lazyNamed(() => import('./pages/Monitoring'), 'AlertsPage');
const DockerMonitor = lazyNamed(() => import('./pages/Monitoring'), 'DockerMonitor');
const MonitoringDashboard = lazyNamed(() => import('./pages/Monitoring'), 'MonitoringDashboard');
const MonitoringSettings = lazyNamed(() => import('./pages/Monitoring'), 'MonitoringSettings');
const ProcessMonitor = lazyNamed(() => import('./pages/Monitoring'), 'ProcessMonitor');
const ServerMonitor = lazyNamed(() => import('./pages/Monitoring'), 'ServerMonitor');
const SystemMonitor = lazyNamed(() => import('./pages/Monitoring'), 'SystemMonitor');
const EncodingUtilityPage = lazyNamed(() => import('./pages/Utilities/EncodingUtilityPage'), 'EncodingUtilityPage');
const JsonUtilityPage = lazyNamed(() => import('./pages/Utilities/JsonUtilityPage'), 'JsonUtilityPage');
const SecurityUtilityPage = lazyNamed(() => import('./pages/Utilities/SecurityUtilityPage'), 'SecurityUtilityPage');
const TextUtilityPage = lazyNamed(() => import('./pages/Utilities/TextUtilityPage'), 'TextUtilityPage');
const UtilitiesOverviewPage = lazyNamed(() => import('./pages/Utilities/UtilitiesOverview'), 'UtilitiesOverviewPage');
const YamlUtilityPage = lazyNamed(() => import('./pages/Utilities/YamlUtilityPage'), 'YamlUtilityPage');
const TerminalWorkspacePage = lazyNamed(() => import('./pages/Terminal/TerminalWorkspace'), 'TerminalWorkspacePage');
const ServersDashboardPage = lazyNamed(() => import('./pages/Servers/ServersDashboard'), 'ServersDashboardPage');
const ServerDetailsPage = lazyNamed(() => import('./pages/Servers/ServerDetails'), 'ServerDetailsPage');
const ServerGroupsPage = lazyNamed(() => import('./pages/Servers/ServerGroupsPage'), 'ServerGroupsPage');
const PortsPage = lazyNamed(() => import('./pages/ProcessesPorts/PortsPage'), 'PortsPage');
const ProcessesPage = lazyNamed(() => import('./pages/ProcessesPorts/ProcessesPage'), 'ProcessesPage');
const WorkspaceDetailsPage = lazyNamed(() => import('./pages/Workspaces/WorkspaceDetails'), 'WorkspaceDetailsPage');
const WorkspacesPage = lazyNamed(() => import('./pages/Workspaces/Workspaces'), 'WorkspacesPage');

function RouteSuspenseFallback() {
  return (
    <>
      <TopProgressBar active />
      <LoadingSkeleton variant="cards" count={3} label="Loading module..." />
    </>
  );
}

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
    <DevStationMotionProvider>
      <ToastProvider>
        <WebsiteIntroCoordinator agentState={agentState} />
        <AppShell agentState={agentState}>
          <Suspense fallback={<RouteSuspenseFallback />}>
            <Routes>
              <Route path="/" element={<OverviewPage agentState={agentState} />} />
              <Route path="/showcase" element={<ShowcasePage />} />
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
              <Route path="/integrations" element={<AIToolsBrowserMCPPage />} />
              <Route path="/system" element={<SystemOverviewPage agentState={agentState} />} />
              <Route path="/system/capabilities" element={<SystemCapabilitiesPage />} />
              <Route path="/system/versions" element={<SystemReleaseInfoPage agentState={agentState} />} />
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
          </Suspense>
        </AppShell>
      </ToastProvider>
    </DevStationMotionProvider>
  );
}

function shouldUseBrowserRouter() {
  if (typeof window === 'undefined') return false;
  if (window.location?.protocol === 'file:') return false;
  return import.meta.env.BASE_URL === '/';
}

function App() {
  const agentState = useAgentStatus();
  const Router = shouldUseBrowserRouter() ? BrowserRouter : HashRouter;

  return (
    <ErrorBoundary>
      <Router>
        <DevStationRoutes agentState={agentState} />
      </Router>
    </ErrorBoundary>
  );
}

export default App;
