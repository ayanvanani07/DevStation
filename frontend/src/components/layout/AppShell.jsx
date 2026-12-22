import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import './AppShell.css';

export function AppShell({ agentState, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();

  return (
    <div className="ds-shell">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((prev) => !prev)} />
      <div className="ds-shell__main">
        <Header agentState={agentState} />
        <main className="ds-shell__content">
          <div key={location.pathname} className="ds-shell__route-bar" aria-hidden="true" />
          <div key={`${location.pathname}-view`} className="ds-shell__container ds-page-transition">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
