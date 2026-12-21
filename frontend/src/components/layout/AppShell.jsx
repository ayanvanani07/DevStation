import { useState } from 'react';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import './AppShell.css';

export function AppShell({ agentState, children }) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="ds-shell">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((prev) => !prev)} />
      <div className="ds-shell__main">
        <Header agentState={agentState} />
        <main className="ds-shell__content">
          <div className="ds-shell__container">{children}</div>
        </main>
      </div>
    </div>
  );
}
