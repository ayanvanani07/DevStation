import { AlertTriangle, Menu, RefreshCw, ShieldCheck, Sparkles } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { findNavItemByPath } from '../../routes/navigation';
import { Button } from '../ui/Button';
import { StatusIndicator } from '../ui/StatusIndicator';
import './Header.css';

export function Header({ agentState, onOpenMobileNav }) {
  const location = useLocation();
  const currentItem = findNavItemByPath(location.pathname);
  const PageIcon = currentItem?.icon;

  const statusLabel =
    agentState.status === 'connected'
      ? 'Agent Connected'
      : agentState.status === 'loading'
        ? 'Checking Agent...'
        : 'Agent Offline';

  const isPaired = Boolean(agentState.sessionInfo?.authenticated);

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

        {PageIcon && (
          <span className="ds-header__page-icon" aria-hidden="true">
            <PageIcon size={14} strokeWidth={1.85} />
          </span>
        )}

        <div className="ds-header__title-group">
          <h1 className="ds-header__title">{currentItem?.label || 'DevStation'}</h1>
          {currentItem?.description && (
            <>
              <span className="ds-header__divider" aria-hidden="true">
                /
              </span>
              <span className="ds-header__subtitle" title={currentItem.description}>
                {currentItem.description}
              </span>
            </>
          )}
        </div>
      </div>

      <div className="ds-header__right">
        <Link
          to="/showcase"
          className="ds-header__pill-link is-showcase ds-header__tour-link"
          title="Product showcase & interactive tour"
        >
          <Sparkles size={12} aria-hidden="true" />
          <span>Showcase</span>
        </Link>

        {agentState.versionMismatch && (
          <span
            className="ds-header__warn-pill"
            title="Frontend and local agent versions do not match"
          >
            <AlertTriangle size={12} aria-hidden="true" />
            <span>Version Mismatch ({agentState.version?.version})</span>
          </span>
        )}

        {!agentState.isDesktop && !agentState.desktopInfo && (
          <Link
            to="/settings"
            className={`ds-header__pill-link ${isPaired ? 'is-paired' : 'is-unpaired'}`}
          >
            <ShieldCheck size={12} aria-hidden="true" />
            <span>{isPaired ? 'Web Paired' : 'Pair Browser'}</span>
          </Link>
        )}

        <div className="ds-header__agent-pill">
          <StatusIndicator state={agentState.status} label={statusLabel} />
          <span className="ds-header__agent-divider" aria-hidden="true" />
          <Button
            variant="ghost"
            size="sm"
            className="ds-header__refresh-btn"
            onClick={agentState.retry}
            disabled={agentState.status === 'loading'}
            aria-label="Refresh agent status"
            title="Refresh agent status"
          >
            <RefreshCw
              size={13}
              className={agentState.status === 'loading' ? 'ds-spin' : ''}
            />
            <span className="ds-header__refresh-label">Refresh</span>
          </Button>
        </div>
      </div>
    </header>
  );
}
