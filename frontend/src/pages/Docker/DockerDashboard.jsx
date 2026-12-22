import { AlertTriangle, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchContainers,
  fetchDockerActivity,
  fetchDockerContexts,
  fetchDockerImages,
  fetchDockerNetworks,
  fetchDockerStatus,
  fetchDockerVolumes,
  switchDockerContext,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './DockerDashboard.css';

function engineVariant(engineStatus) {
  if (engineStatus === 'running') return 'success';
  if (engineStatus === 'daemon_stopped') return 'warning';
  return 'error';
}

export function DockerDashboardPage() {
  const [status, setStatus] = useState(null);
  const [contexts, setContexts] = useState([]);
  const [counts, setCounts] = useState({
    running: null,
    stopped: null,
    images: null,
    volumes: null,
    networks: null,
  });
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [pendingContext, setPendingContext] = useState(null);
  const [switching, setSwitching] = useState(false);

  const loadOverview = async () => {
    setLoading(true);
    try {
      const st = await fetchDockerStatus();
      setStatus(st);
      const act = await fetchDockerActivity(12).catch(() => []);
      setActivities(act);

      if (st.cli_available) {
        const ctxList = await fetchDockerContexts().catch(() => []);
        setContexts(ctxList);
      }

      if (st.daemon_running) {
        const [conts, imgs, vols, nets] = await Promise.all([
          fetchContainers(true),
          fetchDockerImages(),
          fetchDockerVolumes(),
          fetchDockerNetworks(),
        ]);
        const running = conts.filter((c) => c.state === 'running').length;
        setCounts({
          running,
          stopped: conts.length - running,
          images: imgs.length,
          volumes: vols.length,
          networks: nets.length,
        });
      } else {
        setCounts({ running: null, stopped: null, images: null, volumes: null, networks: null });
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect Docker environment.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchDockerStatus()
      .then(async (st) => {
        if (!active) return;
        setStatus(st);
        const [act, ctxList] = await Promise.all([
          fetchDockerActivity(12).catch(() => []),
          st.cli_available ? fetchDockerContexts().catch(() => []) : Promise.resolve([]),
        ]);
        if (!active) return;
        setActivities(act);
        setContexts(ctxList);

        if (st.daemon_running) {
          const [conts, imgs, vols, nets] = await Promise.all([
            fetchContainers(true),
            fetchDockerImages(),
            fetchDockerVolumes(),
            fetchDockerNetworks(),
          ]);
          if (!active) return;
          const running = conts.filter((c) => c.state === 'running').length;
          setCounts({
            running,
            stopped: conts.length - running,
            images: imgs.length,
            volumes: vols.length,
            networks: nets.length,
          });
        }
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to inspect Docker environment.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleConfirmSwitch = async () => {
    if (!pendingContext) return;
    setSwitching(true);
    try {
      await switchDockerContext(pendingContext, true);
      setPendingContext(null);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to switch Docker context.');
    } finally {
      setSwitching(false);
    }
  };

  return (
    <div className="ds-docker-dashboard">
      <DockerNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={loadOverview} disabled={loading}>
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

      {status?.troubleshooting && (
        <div className="ds-diff-notice" role="status">
          <strong>Engine Notice ({status.engine_status}):</strong> {status.troubleshooting}
        </div>
      )}

      <div className="ds-docker-stats">
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Docker Engine</span>
          <div>
            <Badge variant={engineVariant(status?.engine_status)}>
              {status ? status.engine_status : loading ? 'checking...' : 'unknown'}
            </Badge>
          </div>
        </div>
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Running Containers</span>
          <span className="ds-docker-stat__val mono">{counts.running ?? '—'}</span>
        </div>
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Stopped Containers</span>
          <span className="ds-docker-stat__val mono">{counts.stopped ?? '—'}</span>
        </div>
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Images</span>
          <span className="ds-docker-stat__val mono">{counts.images ?? '—'}</span>
        </div>
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Volumes</span>
          <span className="ds-docker-stat__val mono">{counts.volumes ?? '—'}</span>
        </div>
        <div className="ds-docker-stat">
          <span className="ds-docker-stat__label">Networks</span>
          <span className="ds-docker-stat__val mono">{counts.networks ?? '—'}</span>
        </div>
      </div>

      <div className="ds-docker-dashboard__grid">
        <Card title="Docker Runtime Environment" subtitle="CLI, Compose v2, Engine, and active context state.">
          {loading && !status ? (
            <div className="ds-empty-state">Probing Docker CLI and Engine...</div>
          ) : (
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>CLI Version</dt>
                <dd className="mono">{status?.cli_version || 'Not installed'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Compose Version</dt>
                <dd className="mono">{status?.compose_version || 'Unavailable'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Engine Version</dt>
                <dd className="mono">{status?.engine_version || 'Daemon offline'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Operating System / Driver</dt>
                <dd className="mono">
                  {status?.operating_system || '—'}
                  {status?.storage_driver ? ` • ${status.storage_driver}` : ''}
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Executable Path</dt>
                <dd className="mono">{status?.executable_path || '—'}</dd>
              </div>
            </dl>
          )}
        </Card>

        <Card
          title="Docker Contexts"
          subtitle="Explicit confirmation is required before switching the active Docker CLI context."
        >
          {contexts.length === 0 ? (
            <div className="ds-empty-state">No Docker contexts reported.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Context</th>
                    <th>Endpoint</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {contexts.map((c) => (
                    <tr key={c.name}>
                      <td className="mono">
                        {c.name}{' '}
                        {c.current && <Badge variant="success">Active</Badge>}
                      </td>
                      <td className="mono ds-docker-endpoint">{c.docker_endpoint || '—'}</td>
                      <td>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={c.current}
                          onClick={() => setPendingContext(c.name)}
                        >
                          {c.current ? 'Active' : 'Use'}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Card
        title="Recent Docker & Compose Activity"
        subtitle="Operations executed through DevStation."
        action={
          <Link to="/docker/containers">
            <Button variant="secondary" size="sm">
              Open Containers
            </Button>
          </Link>
        }
      >
        {activities.length === 0 ? (
          <div className="ds-empty-state">No Docker activity recorded yet.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Message</th>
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

      <ConfirmDialog
        open={Boolean(pendingContext)}
        title="Switch Active Docker Context"
        message={
          pendingContext
            ? `Switch active Docker CLI context to "${pendingContext}"?`
            : ''
        }
        detail="Subsequent Docker commands will target this Engine context until switched back."
        confirmLabel="Switch Context"
        busy={switching}
        onConfirm={handleConfirmSwitch}
        onCancel={() => setPendingContext(null)}
      />
    </div>
  );
}
