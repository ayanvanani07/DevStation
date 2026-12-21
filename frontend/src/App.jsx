import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { useAgentStatus } from './hooks/useAgentStatus';
import { ModulePlaceholderPage } from './pages/ModulePlaceholderPage';
import { OverviewPage } from './pages/OverviewPage';
import { ALL_NAV_ITEMS } from './routes/navigation';

export function DevStationRoutes({ agentState }) {
  const plannedItems = ALL_NAV_ITEMS.filter((item) => item.path !== '/');

  return (
    <AppShell agentState={agentState}>
      <Routes>
        <Route path="/" element={<OverviewPage agentState={agentState} />} />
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
