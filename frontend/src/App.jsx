import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { useAgentStatus } from './hooks/useAgentStatus';
import { EnvironmentPage } from './pages/Environment/Environment';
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
      item.path !== '/environment'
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
