import { Badge } from '../ui/Badge';
import { Card } from '../ui/Card';
import './GitStatus.css';

export function GitStatus({ status, remoteCount, latestCommit }) {
  if (!status) return null;

  return (
    <div className="ds-git-status-grid">
      <Card title="Working Tree" subtitle={status.is_dirty ? 'Uncommitted changes' : 'Clean tree'}>
        <div className="ds-git-stat-row">
          <Badge variant={status.has_conflicts ? 'error' : status.is_dirty ? 'active' : 'muted'}>
            {status.has_conflicts
              ? `${status.conflicted_count} conflicted`
              : status.is_dirty
                ? `${status.changes.length} changed`
                : 'Clean'}
          </Badge>
        </div>
        <div className="ds-git-counts mono">
          <span>Staged: {status.staged_count}</span>
          <span>Unstaged: {status.unstaged_count}</span>
          <span>Untracked: {status.untracked_count}</span>
        </div>
      </Card>

      <Card title="Branch & Tracking" subtitle={status.is_detached ? 'Detached HEAD' : 'Active branch'}>
        <div className="ds-git-branch mono">{status.branch}</div>
        <div className="ds-git-counts mono">
          <span>Upstream: {status.upstream || 'None'}</span>
          {status.upstream && (
            <span>
              +{status.ahead} / -{status.behind}
            </span>
          )}
        </div>
      </Card>

      <Card title="Latest Commit" subtitle={latestCommit ? latestCommit.author : 'No commits yet'}>
        {latestCommit ? (
          <>
            <div className="ds-git-commit-title">
              <span className="mono">{latestCommit.short_hash}</span> · {latestCommit.message}
            </div>
            <div className="ds-git-counts mono">
              <span>{new Date(latestCommit.date).toLocaleString()}</span>
            </div>
          </>
        ) : (
          <div className="ds-muted-text">Repository has no commits yet.</div>
        )}
      </Card>

      <Card title="Remotes" subtitle="Configured upstreams">
        <div className="ds-env-metric mono">{remoteCount}</div>
        <div className="ds-git-counts">
          <span>{remoteCount === 1 ? '1 remote configured' : `${remoteCount} remotes configured`}</span>
        </div>
      </Card>
    </div>
  );
}
