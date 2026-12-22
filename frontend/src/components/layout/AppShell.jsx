import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AnimatedDrawer, AnimatedPage } from '../../motion';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import './AppShell.css';

export function AppShell({ agentState, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="ds-shell">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((prev) => !prev)} />
      <AnimatedDrawer
        open={mobileNavOpen}
        title="DevStation Navigation"
        side="left"
        width={290}
        onClose={() => setMobileNavOpen(false)}
      >
        <Sidebar
          collapsed={false}
          isMobileDrawer
          onNavigate={() => setMobileNavOpen(false)}
        />
      </AnimatedDrawer>
      <div className="ds-shell__main">
        <Header agentState={agentState} onOpenMobileNav={() => setMobileNavOpen(true)} />
        <main className="ds-shell__content">
          <div key={`${location.pathname}-bar`} className="ds-shell__route-bar" aria-hidden="true" />
          <AnimatedPage key={`${location.pathname}-view`} className="ds-shell__container">
            {children}
          </AnimatedPage>
        </main>
      </div>
    </div>
  );
}
