import { AlertTriangle, ExternalLink, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { DeploymentStatusBadge } from '../../components/hosting/DeploymentStatusBadge';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchDeployments,
  fetchHostedProjects,
  fetchHostingActivity,
  fetchHostingConnections,
  openHostingExternalUrl,
} from '../../services/hostingService';
import { HostingNav } from './HostingNav';
import './HostingDashboard.css';

const ACTIVE_STATES = new Set(['Queued', 'Building', 'Deploying']);

export function HostingDashboardPage() {
  const [connections, setConnections] = useState([]);
  const [projects, setProjects] = useState([]);
  const [deployments, setDeployments] = useState([]);
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const reloadAll = async () => {
    setLoading(true);
    try {
      const [c, p, d, act] = await Promise.all([
        fetchHostingConnections(),
        fetchHostedProjects(),
        fetchDeployments({ limit: 15 }),
        fetchHostingActivity(12),
      ]);
      setConnections(c);
      setProjects(p);
      setDeployments(d);
      setActivities(act);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load hosting overview.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchHostingConnections(),
      fetchHostedProjects(),
      fetchDeployments({ limit: 15 }),
      fetchHostingActivity(12),
    ])
      .then(([c, p, d, act]) => {
        if (!active) return;
        setConnections(c);
        setProjects(p);
        setDeployments(d);
        setActivities(act);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load hosting overview.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const connectedCount = connections.filter((c) => c.connection_status === 'connected').length;
  const activeCount = deployments.filter((d) => ACTIVE_STATES.has(d.deployment_status)).length;
  const failedCount = deployments.filter((d) => d.deployment_status === 'Failed').length;

  return (
    <div className="ds-hosting-dashboard">
      <HostingNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={reloadAll} disabled={loading}>
            <RefreshCw size={13} />
            <span>Refresh</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-hosting-stats">
        <div className="ds-hosting-stat">
          <span className="ds-hosting-stat__label">Connected Providers</span>
          <span className="ds-hosting-stat__val mono">
            {connectedCount} / {connections.length}
          </span>
        </div>
        <div className="ds-hosting-stat">
          <span className="ds-hosting-stat__label">Hosted Projects</span>
          <span className="ds-hosting-stat__val mono">{projects.length}</span>
        </div>
        <div className="ds-hosting-stat">
          <span className="ds-hosting-stat__label">Active Deployments</span>
          <span className="ds-hosting-stat__val mono">{activeCount}</span>
        </div>
        <div className="ds-hosting-stat">
          <span className="ds-hosting-stat__label">Failed Deployments</span>
          <span className="ds-hosting-stat__val mono">{failedCount}</span>
        </div>
      </div>

      <div className="ds-hosting-dashboard__grid">
        <Card
          title="Provider Health"
          subtitle="Connected Vercel, Netlify, and GitHub Pages integrations."
          actions={
            <Link to="/hosting/providers">
              <Button variant="secondary" size="sm">
                Manage Providers
              </Button>
            </Link>
          }
        >
          {loading ? (
            <div className="ds-empty-state">Loading provider connections...</div>
          ) : connections.length === 0 ? (
            <div className="ds-empty-state">
              No hosting accounts connected yet.{' '}
              <Link to="/hosting/providers">Connect Vercel, Netlify, or GitHub Pages</Link>.
            </div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Provider</th>
                    <th>Account</th>
                    <th>Status</th>
                    <th>Projects</th>
                  </tr>
                </thead>
                <tbody>
                  {connections.map((c) => (
                    <tr key={c.id}>
                      <td>{c.name}</td>
                      <td>
                        <Badge variant="muted">{c.provider}</Badge>
                      </td>
                      <td className="mono">{c.account_name || '—'}</td>
                      <td>
                        <Badge variant={c.connection_status === 'connected' ? 'success' : 'error'}>
                          {c.connection_status}
                        </Badge>
                      </td>
                      <td className="mono">{c.project_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card
          title="Recent Deployments"
          subtitle="Synchronized and triggered deployments across hosted projects."
          actions={
            <Link to="/hosting/deployments">
              <Button variant="secondary" size="sm">
                All Deployments
              </Button>
            </Link>
          }
        >
          {loading ? (
            <div className="ds-empty-state">Loading deployments...</div>
          ) : deployments.length === 0 ? (
            <div className="ds-empty-state">
              No deployments recorded yet. Import a hosted project to inspect its deployments.
            </div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Project</th>
                    <th>Env / Branch</th>
                    <th>Status</th>
                    <th>Link</th>
                  </tr>
                </thead>
                <tbody>
                  {deployments.slice(0, 8).map((d) => (
                    <tr key={d.id}>
                      <td>
                        <Link to={`/hosting/deployments/${d.id}`} className="ds-table__link">
                          {d.hosted_project_name || `#${d.hosted_project_id}`}
                        </Link>
                      </td>
                      <td className="mono">
                        {d.environment}
                        {d.branch ? ` • ${d.branch}` : ''}
                      </td>
                      <td>
                        <DeploymentStatusBadge
                          status={d.deployment_status}
                          providerStatus={d.provider_status}
                        />
                      </td>
                      <td>
                        {d.deployment_url ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => openHostingExternalUrl(d.deployment_url)}
                          >
                            <ExternalLink size={12} />
                          </Button>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Card title="Recent Hosting Activity" subtitle="Recorded provider syncs, imports, and deployment actions.">
        {activities.length === 0 ? (
          <div className="ds-empty-state">No hosting activity recorded yet.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Details</th>
                  <th>Timestamp</th>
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
  );
}
