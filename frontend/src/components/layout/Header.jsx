import { RefreshCw, ShieldCheck } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { findNavItemByPath } from '../../routes/navigation';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { StatusIndicator } from '../ui/StatusIndicator';
import './Header.css';

export function Header({ agentState }) {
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
        <h1 className="ds-header__title">{currentItem.label}</h1>
        <span className="ds-header__divider" aria-hidden="true">
          /
        </span>
        <span className="ds-header__subtitle">{currentItem.description}</span>
      </div>

      <div className="ds-header__right">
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
          <RefreshCw size={13} />
          <span>Refresh</span>
        </Button>
      </div>
    </header>
  );
}
