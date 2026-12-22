import { AlertTriangle, ExternalLink, RefreshCw, Rocket, Search, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { DeploymentStatusBadge } from '../../components/hosting/DeploymentStatusBadge';
import { TriggerDeployModal } from '../../components/hosting/TriggerDeployModal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  deleteHostedProject,
  fetchHostedProjects,
  openHostingExternalUrl,
  syncHostedProject,
  triggerProjectDeployment,
} from '../../services/hostingService';
import { HostingNav } from './HostingNav';
import './HostedProjects.css';

export function HostedProjectsPage() {
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [providerFilter, setProviderFilter] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [syncingId, setSyncingId] = useState(null);
  const [deployTarget, setDeployTarget] = useState(null);
  const [deploying, setDeploying] = useState(false);
  const [unlinkTarget, setUnlinkTarget] = useState(null);
  const [unlinking, setUnlinking] = useState(false);

  const reloadProjects = async (prov = providerFilter, q = search) => {
    const params = {};
    if (prov) params.provider = prov;
    if (q) params.search = q;
    const rows = await fetchHostedProjects(params);
    setProjects(rows);
  };

  useEffect(() => {
    let active = true;
    const params = {};
    if (providerFilter) params.provider = providerFilter;
    if (search) params.search = search;
    fetchHostedProjects(params)
      .then((rows) => {
        if (!active) return;
        setProjects(rows);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load hosted projects.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [providerFilter, search]);

  const handleSync = async (id) => {
    setSyncingId(id);
    setError(null);
    try {
      await syncHostedProject(id);
      await reloadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Project synchronization failed.');
    } finally {
      setSyncingId(null);
    }
  };

  const handleConfirmDeploy = async (payload) => {
    if (!deployTarget) return;
    setDeploying(true);
    setError(null);
    try {
      const created = await triggerProjectDeployment(deployTarget.id, payload);
      setDeployTarget(null);
      await reloadProjects();
      navigate(`/hosting/deployments/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to trigger deployment.');
    } finally {
      setDeploying(false);
    }
  };

  const handleUnlink = async () => {
    if (!unlinkTarget) return;
    setUnlinking(true);
    try {
      await deleteHostedProject(unlinkTarget.id);
      setUnlinkTarget(null);
      await reloadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove hosted project association.');
    } finally {
      setUnlinking(false);
    }
  };

  return (
    <div className="ds-hosted-projects">
      <HostingNav
        rightSlot={
          <Link to="/hosting/providers">
            <Button variant="secondary" size="sm">
              Import from Provider
            </Button>
          </Link>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Hosted Projects"
        subtitle={`${projects.length} registered hosted project${projects.length === 1 ? '' : 's'}`}
        actions={
          <div className="ds-hosted-projects__filters">
            <select
              className="ds-input"
              value={providerFilter}
              onChange={(e) => setProviderFilter(e.target.value)}
              aria-label="Filter projects by provider"
            >
              <option value="">All Providers</option>
              <option value="vercel">Vercel</option>
              <option value="netlify">Netlify</option>
              <option value="github_pages">GitHub Pages</option>
            </select>
            <div className="ds-projects__search-wrap">
              <Search size={13} className="ds-projects__search-icon" />
              <input
                type="search"
                className="ds-input ds-projects__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search projects..."
                aria-label="Search hosted projects"
              />
            </div>
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading hosted projects...</div>
        ) : projects.length === 0 ? (
          <div className="ds-empty-state">
            No hosted projects imported yet. Connect a provider under{' '}
            <Link to="/hosting/providers">Providers</Link> and click &quot;Sync &amp; Import&quot;.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Provider</th>
                  <th>Production URL</th>
                  <th>Latest Deployment</th>
                  <th>Updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {projects.map((p) => {
                  const canTrigger = Boolean(p.capabilities?.can_trigger_deployment);
                  return (
                    <tr key={p.id}>
                      <td>
                        <Link to={`/hosting/projects/${p.id}`} className="ds-table__link">
                          {p.name}
                        </Link>
                        <div className="mono ds-hosted-proj-sub">
                          {p.framework || 'unknown framework'}
                          {p.local_project_name ? ` • Local: ${p.local_project_name}` : ''}
                        </div>
                      </td>
                      <td>
                        <Badge variant="muted">{p.provider}</Badge>
                      </td>
                      <td>
                        {p.production_url ? (
                          <button
                            type="button"
                            className="ds-hosted-url-btn mono"
                            onClick={() => openHostingExternalUrl(p.production_url)}
                          >
                            <span>{p.production_url}</span>
                            <ExternalLink size={11} />
                          </button>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td>
                        {p.latest_deployment ? (
                          <div className="ds-table__actions">
                            <DeploymentStatusBadge
                              status={p.latest_deployment.deployment_status}
                              providerStatus={p.latest_deployment.provider_status}
                            />
                            <Link
                              to={`/hosting/deployments/${p.latest_deployment.id}`}
                              className="mono ds-hosted-proj-sub"
                            >
                              {p.latest_deployment.environment}
                            </Link>
                          </div>
                        ) : (
                          'No deployments'
                        )}
                      </td>
                      <td className="mono">
                        {p.last_synced_at
                          ? new Date(p.last_synced_at).toLocaleString()
                          : '—'}
                      </td>
                      <td>
                        <div className="ds-table__actions">
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={syncingId === p.id}
                            onClick={() => handleSync(p.id)}
                          >
                            <RefreshCw size={12} />
                            <span>Sync</span>
                          </Button>
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={!canTrigger}
                            title={
                              canTrigger
                                ? 'Trigger deployment'
                                : 'Provider does not support API-triggered deployments'
                            }
                            onClick={() => setDeployTarget(p)}
                          >
                            <Rocket size={12} />
                            <span>Deploy</span>
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setUnlinkTarget(p)}
                            aria-label={`Unlink ${p.name}`}
                          >
                            <Trash2 size={12} />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {deployTarget && (
        <TriggerDeployModal
          open
          project={deployTarget}
          busy={deploying}
          onConfirm={handleConfirmDeploy}
          onCancel={() => setDeployTarget(null)}
        />
      )}

      <ConfirmDialog
        open={Boolean(unlinkTarget)}
        title="Remove Hosted Project Association"
        message={
          unlinkTarget
            ? `Remove "${unlinkTarget.name}" from DevStation?`
            : ''
        }
        detail="Only the local DevStation registration and synced records are deleted. Your remote site on the hosting provider is never deleted."
        confirmLabel="Remove Association"
        busy={unlinking}
        onConfirm={handleUnlink}
        onCancel={() => setUnlinkTarget(null)}
      />
    </div>
  );
}
