import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FolderOpen,
  GitBranch,
  RefreshCw,
  ShieldCheck,
  ShieldOff,
  Trash2,
  X,
} from 'lucide-react';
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
  const [noticeTone, setNoticeTone] = useState('info');
  const [refreshing, setRefreshing] = useState(false);
  const [removeOpen, setRemoveOpen] = useState(false);
  const [removing, setRemoving] = useState(false);

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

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
      pushNotice('Repository status and metadata refreshed.', 'success');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Refresh failed.', 'error');
    } finally {
      setRefreshing(false);
    }
  };

  const handleOpenFolder = async () => {
    try {
      const res = await openRepositoryFolder(repositoryId);
      pushNotice(res.message, 'info');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to open folder.', 'error');
    }
  };

  const handleUnregister = async () => {
    setRemoving(true);
    try {
      await unregisterRepository(repositoryId);
      navigate('/git');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Failed to unregister repository.', 'error');
      setRemoving(false);
      setRemoveOpen(false);
    }
  };

  if (loading) {
    return (
      <div className="ds-git-page">
        <div className="ds-git-skeleton-stack" aria-label="Loading repository overview">
          <div className="ds-git-skeleton-block" />
          <div className="ds-git-skeleton-block is-tall" />
        </div>
      </div>
    );
  }

  if (error || !overview) {
    return (
      <div className="ds-git-page">
        <div className="ds-git-empty">
          <span className="ds-git-empty__icon" aria-hidden="true">
            <AlertTriangle size={20} />
          </span>
          <p>{error || 'Repository not found.'}</p>
          <Link to="/git">
            <Button variant="secondary" size="sm">
              <ArrowLeft size={13} />
              <span>Back to Repositories</span>
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const { repository, status, remote_count, latest_commit, activities, git_cli } = overview;
  const configEntries = utilities?.config_entries || [];

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadOverview}
      />

      {notice && (
        <div
          className={`ds-git-banner is-${noticeTone}`}
          role={noticeTone === 'error' ? 'alert' : 'status'}
        >
          <span className="ds-git-banner__main">
            {noticeTone === 'error' ? (
              <AlertTriangle size={15} />
            ) : noticeTone === 'success' ? (
              <CheckCircle2 size={15} />
            ) : (
              <GitBranch size={15} />
            )}
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-git-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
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
                  <span className="ds-muted-text">Unlinked</span>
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
              <RefreshCw size={13} className={refreshing ? 'ds-spin' : ''} />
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
              className="ds-git-danger-btn"
            >
              <Trash2 size={13} />
              <span>Unregister</span>
            </Button>
          </div>
        </Card>

        <Card title="Repository Activity" subtitle="Recent Git actions recorded by DevStation">
          {activities.length === 0 ? (
            <div className="ds-git-empty">
              <span className="ds-git-empty__icon" aria-hidden="true">
                <GitBranch size={18} />
              </span>
              <p>No recorded Git activity yet.</p>
            </div>
          ) : (
            <div className="ds-git-table-scroll">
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
                    <tr key={a.id} className="ds-git-table-row">
                      <td>
                        <Badge variant="muted">
                          <span className="mono">{a.action}</span>
                        </Badge>
                      </td>
                      <td>{a.message}</td>
                      <td className="mono ds-git-section-meta">
                        {new Date(a.created_at).toLocaleString()}
                      </td>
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
                {utilities.health?.healthy
                  ? 'Healthy'
                  : utilities.health?.operation_state || 'Check Issues'}
              </Badge>
            }
          >
            <div className="ds-detail-stack">
              <dl className="ds-kv-list">
                <div className="ds-kv-list__row">
                  <dt>Commit GPG Signing</dt>
                  <dd>
                    <span
                      className={`ds-git-sign-pill ${utilities.gpg_signing_enabled ? 'is-enabled' : ''
                        }`}
                    >
                      {utilities.gpg_signing_enabled ? (
                        <ShieldCheck size={12} aria-hidden="true" />
                      ) : (
                        <ShieldOff size={12} aria-hidden="true" />
                      )}
                      <span>
                        {utilities.gpg_signing_enabled ? 'Enabled' : 'Not configured'}
                      </span>
                    </span>
                  </dd>
                </div>
              </dl>

              {utilities.gitignore_exists ? (
                <pre className="ds-git-code-scroll mono">
                  {utilities.gitignore_content || '(empty .gitignore)'}
                </pre>
              ) : (
                <div className="ds-git-empty">
                  <p>No .gitignore file present at repository root.</p>
                </div>
              )}
            </div>
          </Card>

          <Card
            title="Local Git Config (Sanitized)"
            subtitle={`Read-only inspection with credentials redacted${configEntries.length > 25 ? ` (showing 25 of ${configEntries.length})` : ''
              }`}
          >
            {configEntries.length === 0 ? (
              <div className="ds-git-empty">
                <p>No local configuration entries found.</p>
              </div>
            ) : (
              <div className="ds-git-table-scroll">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Key</th>
                      <th>Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {configEntries.slice(0, 25).map((entry, idx) => (
                      <tr key={`${entry.key}-${idx}`} className="ds-git-table-row">
                        <td className="mono">{entry.key}</td>
                        <td className="mono ds-git-section-meta">{entry.value}</td>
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
