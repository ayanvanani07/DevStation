import { AlertTriangle, ExternalLink, RefreshCw, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { DeploymentStatusBadge } from '../../components/hosting/DeploymentStatusBadge';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchDeployments,
  fetchHostedProjects,
  openHostingExternalUrl,
  refreshDeploymentStatus,
} from '../../services/hostingService';
import { HostingNav } from './HostingNav';
import './Deployments.css';

const STATUS_OPTIONS = ['', 'Queued', 'Building', 'Deploying', 'Ready', 'Failed', 'Canceled', 'Unknown'];

export function DeploymentsPage() {
  const [deployments, setDeployments] = useState([]);
  const [projects, setProjects] = useState([]);
  const [providerFilter, setProviderFilter] = useState('');
  const [projectFilter, setProjectFilter] = useState('');
  const [envFilter, setEnvFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshingId, setRefreshingId] = useState(null);

  const buildParams = () => {
    const params = {};
    if (providerFilter) params.provider = providerFilter;
    if (projectFilter) params.project_id = Number(projectFilter);
    if (envFilter) params.environment = envFilter;
    if (statusFilter) params.status = statusFilter;
    if (search) params.search = search;
    return params;
  };

  const reloadDeployments = async () => {
    const rows = await fetchDeployments(buildParams());
    setDeployments(rows);
  };

  useEffect(() => {
    let active = true;
    const params = {};
    if (providerFilter) params.provider = providerFilter;
    if (projectFilter) params.project_id = Number(projectFilter);
    if (envFilter) params.environment = envFilter;
    if (statusFilter) params.status = statusFilter;
    if (search) params.search = search;

    Promise.all([fetchDeployments(params), fetchHostedProjects()])
      .then(([rows, projs]) => {
        if (!active) return;
        setDeployments(rows);
        setProjects(projs);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load deployments.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [providerFilter, projectFilter, envFilter, statusFilter, search]);

  const handleRefreshRow = async (id) => {
    setRefreshingId(id);
    setError(null);
    try {
      await refreshDeploymentStatus(id);
      await reloadDeployments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh deployment status.');
    } finally {
      setRefreshingId(null);
    }
  };

  return (
    <div className="ds-deployments-page">
      <HostingNav />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Deployment History"
        subtitle={`${deployments.length} persisted deployment record${deployments.length === 1 ? '' : 's'}`}
        actions={
          <div className="ds-deployments-filters">
            <select
              className="ds-input"
              value={providerFilter}
              onChange={(e) => setProviderFilter(e.target.value)}
              aria-label="Filter deployments by provider"
            >
              <option value="">All Providers</option>
              <option value="vercel">Vercel</option>
              <option value="netlify">Netlify</option>
              <option value="github_pages">GitHub Pages</option>
            </select>

            <select
              className="ds-input"
              value={projectFilter}
              onChange={(e) => setProjectFilter(e.target.value)}
              aria-label="Filter deployments by project"
            >
              <option value="">All Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>

            <select
              className="ds-input"
              value={envFilter}
              onChange={(e) => setEnvFilter(e.target.value)}
              aria-label="Filter deployments by environment"
            >
              <option value="">All Environments</option>
              <option value="production">production</option>
              <option value="preview">preview</option>
            </select>

            <select
              className="ds-input"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter deployments by status"
            >
              {STATUS_OPTIONS.map((st) => (
                <option key={st || 'all'} value={st}>
                  {st || 'All Statuses'}
                </option>
              ))}
            </select>

            <div className="ds-projects__search-wrap">
              <Search size={13} className="ds-projects__search-icon" />
              <input
                type="search"
                className="ds-input ds-projects__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search ID, branch, commit..."
                aria-label="Search deployments"
              />
            </div>
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading deployment history...</div>
        ) : deployments.length === 0 ? (
          <div className="ds-empty-state">
            No deployments match the current filters.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Project / Deployment ID</th>
                  <th>Provider</th>
                  <th>Branch / Commit</th>
                  <th>Environment</th>
                  <th>Status</th>
                  <th>Started</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {deployments.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <Link to={`/hosting/deployments/${d.id}`} className="ds-table__link">
                        {d.hosted_project_name || `Project #${d.hosted_project_id}`}
                      </Link>
                      <div className="mono ds-hosted-proj-sub">{d.provider_deployment_id}</div>
                    </td>
                    <td>
                      <Badge variant="muted">{d.provider}</Badge>
                    </td>
                    <td className="mono">
                      {d.branch || '—'}
                      {d.commit_reference ? ` • ${d.commit_reference}` : ''}
                    </td>
                    <td className="mono">{d.environment}</td>
                    <td>
                      <DeploymentStatusBadge
                        status={d.deployment_status}
                        providerStatus={d.provider_status}
                      />
                    </td>
                    <td className="mono">
                      {d.started_at ? new Date(d.started_at).toLocaleString() : '—'}
                    </td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={refreshingId === d.id}
                          onClick={() => handleRefreshRow(d.id)}
                          aria-label={`Refresh deployment ${d.id}`}
                        >
                          <RefreshCw size={12} />
                        </Button>
                        {d.deployment_url && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => openHostingExternalUrl(d.deployment_url)}
                            aria-label={`Open preview ${d.id}`}
                          >
                            <ExternalLink size={12} />
                          </Button>
                        )}
                        <Link to={`/hosting/deployments/${d.id}`}>
                          <Button variant="secondary" size="sm">
                            Inspect
                          </Button>
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
