import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AnimatedDrawer, AnimatedPage } from '../../motion';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import './AppShell.css';

const SIDEBAR_STORAGE_KEY = 'devstation.sidebar.collapsed';

function readInitialCollapsed() {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1';
  } catch {
    return false;
  }
}

export function AppShell({ agentState, children }) {
  const [collapsed, setCollapsed] = useState(readInitialCollapsed);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? '1' : '0');
    } catch {
      // Ignore storage failures in restricted contexts
    }
  }, [collapsed]);

  return (
    <div className="ds-shell">
      <a href="#ds-main-content" className="ds-skip-link">
        Skip to main content
      </a>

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
        <div
          key={`${location.pathname}-bar`}
          className="ds-shell__route-bar"
          aria-hidden="true"
        />
        <main id="ds-main-content" className="ds-shell__content" tabIndex={-1}>
          <AnimatedPage key={`${location.pathname}-view`} className="ds-shell__container">
            {children}
          </AnimatedPage>
        </main>
      </div>
    </div>
  );
}
