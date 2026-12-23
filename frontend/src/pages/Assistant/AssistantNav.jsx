import { AlertCircle, Shield } from 'lucide-react';
import { motion } from 'motion/react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useMotionPreference } from '../../motion/hooks/useMotionPreference';
import { TRANSITIONS } from '../../motion/transitions';

const PRIMARY_TABS = [
  {
    id: 'workspace',
    label: 'Workspace',
    to: '/assistant',
    matches: (path) => path === '/assistant' || path.startsWith('/assistant/chat'),
  },
  {
    id: 'tasks',
    label: 'Tasks',
    to: '/assistant/tasks',
    matches: (path) => path.startsWith('/assistant/tasks'),
  },
  {
    id: 'engines',
    label: 'Engines & Models',
    to: '/assistant/models',
    matches: (path) => path.startsWith('/assistant/models') || path.startsWith('/assistant/providers'),
    subLinks: [
      { label: 'Local Engines & Models', to: '/assistant/models' },
      { label: 'Providers & API Keys', to: '/assistant/providers' },
    ],
  },
  {
    id: 'governance',
    label: 'Governance & Memory',
    to: '/assistant/permissions',
    matches: (path) =>
      path.startsWith('/assistant/permissions') ||
      path.startsWith('/assistant/tools') ||
      path.startsWith('/integrations'),
    subLinks: [
      { label: 'Permissions & Memory', to: '/assistant/permissions' },
      { label: 'Tools, Browser & MCP', to: '/assistant/tools' },
    ],
  },
  {
    id: 'history',
    label: 'History & Settings',
    to: '/assistant/history',
    matches: (path) => path.startsWith('/assistant/history') || path.startsWith('/assistant/settings'),
    subLinks: [
      { label: 'Usage & Conversations', to: '/assistant/history' },
      { label: 'Settings & Privacy', to: '/assistant/settings' },
    ],
  },
];

export function AssistantNav({
  settings = null,
  activeModel = '',
  pendingApprovalsCount = 0,
  onOpenApprovals = null,
}) {
  const { pathname } = useLocation();
  const { effectiveReduced } = useMotionPreference();

  const currentGroup = PRIMARY_TABS.find((t) => t.matches(pathname));

  const modeTone = settings?.offline_mode
    ? { label: 'offline', cls: 'is-warn' }
    : settings?.allow_external_providers === false
      ? { label: 'local-only', cls: 'is-ok' }
      : { label: 'external ok', cls: '' };

  return (
    <div className="ds-ai-nav-shell">
      <div className="ds-ai-subnav-wrap">
        <nav className="ds-tabs" aria-label="AI Assistant Navigation">
          {PRIMARY_TABS.map((item) => {
            const isActive = item.matches(pathname);
            return (
              <NavLink
                key={item.id}
                to={item.to}
                className={() => `ds-tab ds-tab--motion ${isActive ? 'is-active' : ''}`}
              >
                <>
                  <span className="ds-tab__label">{item.label}</span>
                  {isActive && !effectiveReduced && (
                    <motion.span
                      layoutId="ds-ai-subnav"
                      className="ds-tab__indicator"
                      transition={TRANSITIONS.springSnappy}
                    />
                  )}
                </>
              </NavLink>
            );
          })}
        </nav>

        <div className="ds-ai-status-strip">
          {settings && (
            <span className={`ds-ai-chip ${modeTone.cls}`} title="AI Network Boundary">
              <Shield size={11} aria-hidden="true" />
              <span>{modeTone.label}</span>
            </span>
          )}
          {activeModel && (
            <span className="ds-ai-chip mono" title="Selected Model">
              {activeModel}
            </span>
          )}
          {pendingApprovalsCount > 0 && (
            onOpenApprovals ? (
              <button
                type="button"
                className="ds-ai-chip is-warn ds-ai-chip--btn"
                onClick={onOpenApprovals}
              >
                <AlertCircle size={11} aria-hidden="true" />
                <span>{pendingApprovalsCount} pending gate(s)</span>
              </button>
            ) : (
              <Link to="/assistant" className="ds-ai-chip is-warn">
                <AlertCircle size={11} aria-hidden="true" />
                <span>{pendingApprovalsCount} gate(s)</span>
              </Link>
            )
          )}
        </div>
      </div>

      {currentGroup?.subLinks && (
        <div className="ds-ai-subtabs" role="navigation" aria-label={`${currentGroup.label} sections`}>
          {currentGroup.subLinks.map((sub) => (
            <NavLink
              key={sub.to}
              to={sub.to}
              className={({ isActive }) => `ds-ai-subtab ${isActive ? 'is-active' : ''}`}
            >
              {sub.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  );
}
