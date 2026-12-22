import { Menu, RefreshCw, ShieldCheck, Sparkles } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { findNavItemByPath } from '../../routes/navigation';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { StatusIndicator } from '../ui/StatusIndicator';
import './Header.css';

export function Header({ agentState, onOpenMobileNav }) {
  const location = useLocation();
  const currentItem = findNavItemByPath(location.pathname);

  const statusLabel =
    agentState.status === 'connected'
      ? 'Agent Connected'
      : agentState.status === 'loading'
        ? 'Checking Agent...'
        : 'Agent Offline';

  return (
    <header className="ds-header">
      <div className="ds-header__left">
        <button
          type="button"
          className="ds-header__mobile-menu"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
        >
          <Menu size={17} />
        </button>
        <h1 className="ds-header__title">{currentItem.label}</h1>
        <span className="ds-header__divider" aria-hidden="true">
          /
        </span>
        <span className="ds-header__subtitle">{currentItem.description}</span>
      </div>

      <div className="ds-header__right">
        <Link to="/showcase" className="ds-header__tour-link" title="Product showcase & interactive tour">
          <Badge variant="muted">
            <Sparkles size={11} style={{ marginRight: 4 }} />
            Showcase
          </Badge>
        </Link>
        {agentState.versionMismatch && (
          <Badge variant="warning">Version Mismatch ({agentState.version?.version})</Badge>
        )}
        {!agentState.isDesktop && !agentState.desktopInfo && (
          <Link to="/settings" style={{ textDecoration: 'none' }}>
            <Badge variant={agentState.sessionInfo?.authenticated ? 'active' : 'muted'}>
              <ShieldCheck size={12} style={{ marginRight: 4 }} />
              {agentState.sessionInfo?.authenticated ? 'Web Paired' : 'Pair Browser'}
            </Badge>
          </Link>
        )}
        <StatusIndicator state={agentState.status} label={statusLabel} />
        <Button
          variant="secondary"
          size="sm"
          onClick={agentState.retry}
          disabled={agentState.status === 'loading'}
          aria-label="Refresh agent status"
        >
          <RefreshCw size={13} className={agentState.status === 'loading' ? 'ds-spin' : ''} />
          <span>Refresh</span>
        </Button>
      </div>
    </header>
  );
}
