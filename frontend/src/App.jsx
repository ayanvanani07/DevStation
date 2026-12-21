import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { useAgentStatus } from './hooks/useAgentStatus';
import { EnvironmentPage } from './pages/Environment/Environment';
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
      item.path !== '/git'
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
        <Route path="/git" element={<GitOverviewPage />} />
        <Route path="/git/:repositoryId" element={<GitRepositoryPage />} />
        <Route path="/git/:repositoryId/changes" element={<GitChangesPage />} />
        <Route path="/git/:repositoryId/history" element={<GitHistoryPage />} />
        <Route path="/git/:repositoryId/branches" element={<GitBranchesPage />} />
        <Route path="/git/:repositoryId/remotes" element={<GitRemotesPage />} />
        <Route path="/git/:repositoryId/tags" element={<GitTagsPage />} />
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
    <HashRouter>
      <DevStationRoutes agentState={agentState} />
    </HashRouter>
  );
}

export default App;
