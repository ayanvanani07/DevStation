import { FolderOpen, RefreshCw, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { GitConflictPanel } from '../../components/git/GitConflictPanel';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { GitStatus } from '../../components/git/GitStatus';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchRepositoryOverview,
  fetchRepositoryUtilities,
  openRepositoryFolder,
  refreshRepository,
  unregisterRepository,
} from '../../services/gitService';
import './GitRepository.css';

export function GitRepositoryPage() {
  const { repositoryId } = useParams();
  const navigate = useNavigate();

  const [overview, setOverview] = useState(null);
  const [utilities, setUtilities] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [removeOpen, setRemoveOpen] = useState(false);
  const [removing, setRemoving] = useState(false);

  const reloadOverview = useCallback(async () => {
    setError(null);
    try {
      const data = await fetchRepositoryOverview(repositoryId);
      setOverview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load repository overview.');
    } finally {
      setLoading(false);
    }
  }, [repositoryId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchRepositoryOverview(repositoryId),
      typeof fetchRepositoryUtilities === 'function'
        ? Promise.resolve(fetchRepositoryUtilities(repositoryId)).catch(() => null)
        : Promise.resolve(null),
    ])
      .then(([data, utilData]) => {
        if (!active) return;
        setOverview(data);
        setUtilities(utilData || null);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load repository overview.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setNotice(null);
    try {
      const data = await refreshRepository(repositoryId);
      setOverview(data);
      setNotice('Repository status and metadata refreshed.');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Refresh failed.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleOpenFolder = async () => {
    try {
      const res = await openRepositoryFolder(repositoryId);
      setNotice(res.message);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to open folder.');
    }
  };

  const handleUnregister = async () => {
    setRemoving(true);
    try {
      await unregisterRepository(repositoryId);
      navigate('/git');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to unregister repository.');
      setRemoving(false);
      setRemoveOpen(false);
    }
  };

  if (loading) {
    return (
      <Card title="Repository">
        <div className="ds-projects__state">Loading repository overview...</div>
      </Card>
    );
  }

  if (error || !overview) {
    return (
      <Card title="Unable to Load Repository">
        <div className="ds-projects__empty">
          <p>{error || 'Repository not found.'}</p>
          <Link to="/git">
            <Button variant="secondary" size="sm">
              Back to Repositories
            </Button>
          </Link>
        </div>
      </Card>
    );
  }

  const { repository, status, remote_count, latest_commit, activities, git_cli } = overview;

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadOverview}
      />

      {notice && (
        <div className="ds-notice" role="status">
          <span>{notice}</span>
          <button type="button" className="ds-notice__close" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      <GitStatus status={status} remoteCount={remote_count} latestCommit={latest_commit} />

      <GitConflictPanel status={status} projectId={repository?.project_id} />

      <div className="ds-detail-grid">
        <Card title="Repository Metadata" subtitle="Registered configuration & actions">
          <dl className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Repository Root</dt>
              <dd className="mono">{repository.repository_path}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Linked Project</dt>
              <dd>
                {repository.project_id ? (
                  <Link to={`/projects/${repository.project_id}`} className="ds-table__link">
                    {repository.project_name}
                  </Link>
                ) : (
                  'Unlinked'
                )}
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Default Branch</dt>
              <dd className="mono">{repository.default_branch || 'Unknown'}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Git CLI</dt>
              <dd className="mono">
                {git_cli?.available ? `v${git_cli.version}` : 'Unavailable'}
              </dd>
            </div>
          </dl>

          <div className="ds-git-repo-actions">
            <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={refreshing}>
              <RefreshCw size={13} />
              <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleOpenFolder}>
              <FolderOpen size={13} />
              <span>Open Directory</span>
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setRemoveOpen(true)}
              className="ds-confirm__danger-btn"
            >
              <Trash2 size={13} />
              <span>Unregister</span>
            </Button>
          </div>
        </Card>

        <Card title="Repository Activity" subtitle="Recent Git actions recorded by DevStation">
          {activities.length === 0 ? (
            <div className="ds-projects__state">No recorded Git activity yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Details</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {activities.map((a) => (
                    <tr key={a.id}>
                      <td className="mono">{a.action}</td>
                      <td>{a.message}</td>
                      <td className="mono">{new Date(a.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {utilities && (
        <div className="ds-detail-grid">
          <Card
            title=".gitignore & File Health"
            subtitle={`Tracked: ${utilities.tracked_count} · Ignored: ${utilities.ignored_count}`}
            action={
              <Badge variant={utilities.health?.healthy ? 'active' : 'error'}>
                {utilities.health?.healthy ? 'Healthy' : utilities.health?.operation_state || 'Check Issues'}
              </Badge>
            }
          >
            <div className="ds-detail-stack">
              <div className="ds-kv-list__row">
                <dt>Commit GPG Signing</dt>
                <dd className="mono">{utilities.gpg_signing_enabled ? 'Enabled' : 'Not configured'}</dd>
              </div>
              {utilities.gitignore_exists ? (
                <pre className="ds-browser__code mono" style={{ maxHeight: 200 }}>
                  {utilities.gitignore_content || '(empty .gitignore)'}
                </pre>
              ) : (
                <div className="ds-muted-text">No .gitignore file present at repository root.</div>
              )}
            </div>
          </Card>

          <Card title="Local Git Config (Sanitized)" subtitle="Read-only inspection with credentials redacted">
            {utilities.config_entries.length === 0 ? (
              <div className="ds-projects__state">No local configuration entries found.</div>
            ) : (
              <div className="ds-table-wrap" style={{ maxHeight: 240 }}>
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Key</th>
                      <th>Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {utilities.config_entries.slice(0, 25).map((entry, idx) => (
                      <tr key={`${entry.key}-${idx}`}>
                        <td className="mono">{entry.key}</td>
                        <td className="mono">{entry.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      <ConfirmDialog
        open={removeOpen}
        title="Unregister Repository"
        message={`Unregister '${repository.repository_name}' from DevStation?`}
        detail={`Only the database entry is removed. The directory '${repository.repository_path}' and its Git history are not modified or deleted.`}
        confirmLabel="Unregister"
        busy={removing}
        onConfirm={handleUnregister}
        onCancel={() => setRemoveOpen(false)}
      />
    </div>
  );
}
