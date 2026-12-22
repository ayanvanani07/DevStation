import { ArrowDown, ArrowLeft, ArrowUp, RefreshCw, Terminal as TerminalIcon } from 'lucide-react';
import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { fetchRemote, pullRemote, pushRemote } from '../../services/gitService';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './GitNavTabs.css';

export function GitNavTabs({ repositoryId, repository, onAfterSync }) {
  const [syncing, setSyncing] = useState(null);
  const [syncMessage, setSyncMessage] = useState(null);
  const [syncError, setSyncError] = useState(null);

  const navItems = [
    { label: 'Overview', to: `/git/${repositoryId}`, end: true },
    { label: 'Changes', to: `/git/${repositoryId}/changes` },
    { label: 'History', to: `/git/${repositoryId}/history` },
    { label: 'Branches', to: `/git/${repositoryId}/branches` },
    { label: 'Remotes', to: `/git/${repositoryId}/remotes` },
    { label: 'Tags', to: `/git/${repositoryId}/tags` },
  ];

  const handleSync = async (op) => {
    setSyncing(op);
    setSyncError(null);
    setSyncMessage(null);
    try {
      let res;
      if (op === 'fetch') {
        res = await fetchRemote(repositoryId, { all_remotes: true, prune: false });
      } else if (op === 'pull') {
        res = await pullRemote(repositoryId, {});
      } else {
        res = await pushRemote(repositoryId, {});
      }

      if (res.has_conflicts) {
        setSyncError(`Pull resulted in merge conflicts: ${res.output}`);
      } else {
        const warnText = res.warnings?.length ? ` (${res.warnings.join(' ')})` : '';
        setSyncMessage(`${res.output}${warnText}`);
      }
      if (onAfterSync) {
        await onAfterSync();
      }
    } catch (err) {
      setSyncError(err instanceof Error ? err.message : `Failed to ${op}.`);
    } finally {
      setSyncing(null);
    }
  };

  return (
    <div className="ds-git-header">
      <div className="ds-git-header__top">
        <div className="ds-git-header__title-wrap">
          <Link to="/git" className="ds-back-link">
            <ArrowLeft size={14} />
            <span>Repositories</span>
          </Link>
          <div className="ds-git-header__title-row">
            <h2 className="ds-project-detail__title">
              {repository?.repository_name || `Repository #${repositoryId}`}
            </h2>
            {repository?.current_branch && (
              <Badge variant="active">{repository.current_branch}</Badge>
            )}
          </div>
          {repository?.repository_path && (
            <p className="ds-project-detail__path mono">{repository.repository_path}</p>
          )}
        </div>

        <div className="ds-git-header__sync">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleSync('fetch')}
            disabled={Boolean(syncing)}
          >
            <RefreshCw size={13} />
            <span>{syncing === 'fetch' ? 'Fetching...' : 'Fetch'}</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleSync('pull')}
            disabled={Boolean(syncing)}
          >
            <ArrowDown size={13} />
            <span>{syncing === 'pull' ? 'Pulling...' : 'Pull'}</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => handleSync('push')}
            disabled={Boolean(syncing)}
          >
            <ArrowUp size={13} />
            <span>{syncing === 'push' ? 'Pushing...' : 'Push'}</span>
          </Button>
          <Link
            to={repository?.project_id ? `/terminal?projectId=${repository.project_id}` : '/terminal'}
            className="ds-btn ds-btn--secondary ds-btn--sm"
          >
            <TerminalIcon size={13} />
            <span>Open Terminal</span>
          </Link>
        </div>
      </div>

      {syncMessage && (
        <div className="ds-notice" role="status">
          <span className="mono">{syncMessage}</span>
          <button type="button" className="ds-notice__close" onClick={() => setSyncMessage(null)}>
            Dismiss
          </button>
        </div>
      )}

      {syncError && (
        <div className="ds-form__error" role="alert">
          {syncError}
        </div>
      )}

      <nav className="ds-tabs" aria-label="Git repository sections">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) => `ds-tab ${isActive ? 'is-active' : ''}`}
          >
            {item.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
