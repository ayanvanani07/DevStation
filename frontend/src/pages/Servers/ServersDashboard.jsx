import {
  Activity,
  ExternalLink,
  Layers,
  Network,
  Play,
  Plus,
  Radar,
  RefreshCw,
  RotateCw,
  Square,
  Trash2,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import { fetchProjects } from '../../services/projectService';
import {
  checkPortConflict,
  createLocalServer,
  deleteLocalServer,
  discoverLocalServers,
  fetchLocalServers,
  restartLocalServer,
  startLocalServer,
  stopLocalServer,
  triggerServerHealthCheck,
} from '../../services/terminalServerService';
import { ServerDiscoveryModal } from './ServerDiscoveryModal';
import './Servers.css';

const HEALTH_VARIANT = {
  healthy: 'success',
  degraded: 'warning',
  unhealthy: 'error',
  unknown: 'neutral',
};

const STATUS_VARIANT = {
  running: 'success',
  starting: 'warning',
  stopping: 'warning',
  failed: 'error',
  stopped: 'neutral',
  unknown: 'neutral',
};

export function ServersDashboardPage() {
  const [servers, setServers] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [discoveryOpen, setDiscoveryOpen] = useState(false);
  const [candidates, setCandidates] = useState([]);
  const [discovering, setDiscovering] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [portConflictModal, setPortConflictModal] = useState(null);

  const [form, setForm] = useState({
    name: '',
    project_id: '',
    server_type: 'custom',
    working_directory: '',
    startup_command: '',
    expected_port: '3000',
    host: '127.0.0.1',
    health_check_type: 'http',
    health_check_url: '',
  });

  const loadServers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [srvList, projList] = await Promise.all([
        fetchLocalServers(),
        fetchProjects().catch(() => ({ projects: [] })),
      ]);
      setServers(srvList || []);
      setProjects(Array.isArray(projList) ? projList : projList.projects || []);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchLocalServers(), fetchProjects().catch(() => ({ projects: [] }))])
      .then(([srvList, projList]) => {
        if (!active) return;
        setServers(srvList || []);
        setProjects(Array.isArray(projList) ? projList : projList.projects || []);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(normalizeApiError(err));
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useLiveEvents((msg) => {
    if (msg?.type?.startsWith('server.')) {
      fetchLocalServers()
        .then((srvList) => setServers(srvList || []))
        .catch(() => {});
    }
  });

  async function handleDiscover() {
    setDiscoveryOpen(true);
    setDiscovering(true);
    try {
      const list = await discoverLocalServers();
      setCandidates(list || []);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setDiscovering(false);
    }
  }

  async function handleCreateSubmit(e) {
    e.preventDefault();
    setError(null);
    try {
      const created = await createLocalServer({
        name: form.name.trim(),
        project_id: form.project_id ? Number(form.project_id) : null,
        server_type: form.server_type,
        working_directory: form.working_directory.trim(),
        startup_command: form.startup_command.trim(),
        expected_port: form.expected_port ? Number(form.expected_port) : null,
        host: form.host.trim() || '127.0.0.1',
        health_check_type: form.health_check_type,
        health_check_url: form.health_check_url.trim() || null,
      });
      setServers((prev) => [...prev, created]);
      setCreateOpen(false);
      setForm({
        name: '',
        project_id: '',
        server_type: 'custom',
        working_directory: '',
        startup_command: '',
        expected_port: '3000',
        host: '127.0.0.1',
        health_check_type: 'http',
        health_check_url: '',
      });
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleStart(srv, overridePort = null) {
    setError(null);
    setNotice(null);
    try {
      if (!overridePort && srv.expected_port) {
        const diag = await checkPortConflict(srv.expected_port, srv.host).catch(() => null);
        if (diag && diag.in_use) {
          setPortConflictModal({ server: srv, diagnostic: diag });
          return;
        }
      }
      const updated = await startLocalServer(srv.id, overridePort);
      setServers((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setPortConflictModal(null);
      setNotice(`Started ${updated.name}${updated.pid ? ` (PID ${updated.pid})` : ''}.`);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleStop(srv) {
    setError(null);
    try {
      const updated = await stopLocalServer(srv.id, false);
      setServers((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleRestart(srv) {
    setError(null);
    try {
      const updated = await restartLocalServer(srv.id);
      setServers((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleHealthCheck(srv) {
    setError(null);
    try {
      const result = await triggerServerHealthCheck(srv.id);
      setNotice(`${srv.name}: ${result.message}`);
      await loadServers();
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handlePickFolder() {
    if (window.devstationDesktop?.pickDirectory) {
      const dir = await window.devstationDesktop.pickDirectory();
      if (dir) {
        setForm((prev) => ({ ...prev, working_directory: dir }));
      }
    }
  }

  const runningCount = servers.filter((s) => s.status === 'running').length;

  return (
    <div className="ds-servers-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Local Servers</h1>
          <p className="ds-page-subtitle">
            Manage registered development servers, lifecycle controls, health checks, and rotating output logs.
          </p>
        </div>
        <div className="ds-servers-actions">
          <Link to="/server-groups" className="ds-btn ds-btn--secondary ds-btn--sm">
            <Layers size={14} /> Server Groups
          </Link>
          <Link to="/ports" className="ds-btn ds-btn--secondary ds-btn--sm">
            <Network size={14} /> Ports & Conflicts
          </Link>
          <Button variant="secondary" size="sm" onClick={handleDiscover}>
            <Radar size={14} /> Discover Servers
          </Button>
          <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus size={14} /> Register Server
          </Button>
          <Button variant="secondary" size="sm" onClick={loadServers} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'ds-spin' : ''} /> Refresh
          </Button>
        </div>
      </div>

      {error && <div className="ds-banner ds-banner--error">{error}</div>}
      {notice && <div className="ds-banner ds-banner--info">{notice}</div>}

      <div className="ds-servers-summary">
        <Card>
          <div className="ds-stat-label">Registered Servers</div>
          <div className="ds-stat-value">{servers.length}</div>
        </Card>
        <Card>
          <div className="ds-stat-label">Running</div>
          <div className="ds-stat-value">{runningCount}</div>
        </Card>
        <Card>
          <div className="ds-stat-label">Healthy</div>
          <div className="ds-stat-value">{servers.filter((s) => s.health_status === 'healthy').length}</div>
        </Card>
        <Card>
          <div className="ds-stat-label">Port Conflicts</div>
          <div className="ds-stat-value">{servers.filter((s) => s.port_conflict_pid).length}</div>
        </Card>
      </div>

      {loading ? (
        <LoadingSkeleton variant="cards" count={4} label="Loading registered local servers..." />
      ) : servers.length === 0 ? (
        <Card className="ds-empty-box">
          <h3>No Local Servers Registered</h3>
          <p className="ds-muted">
            Click <strong>Discover Servers</strong> to inspect your registered DevStation projects, or{' '}
            <strong>Register Server</strong> to configure any startup command manually.
          </p>
        </Card>
      ) : (
        <div className="ds-servers-grid">
          {servers.map((srv) => (
            <Card key={srv.id} className="ds-server-card">
              <div className="ds-server-card__top">
                <div>
                  <Link to={`/servers/${srv.id}`} className="ds-server-card__title">
                    {srv.name}
                  </Link>
                  <div className="ds-muted">
                    {srv.project_name ? `${srv.project_name} · ` : ''}
                    {srv.server_type}
                  </div>
                </div>
                <div className="ds-server-card__badges">
                  <Badge variant={STATUS_VARIANT[srv.status] || 'neutral'}>{srv.status}</Badge>
                  <Badge variant={HEALTH_VARIANT[srv.health_status] || 'neutral'}>
                    {srv.health_status}
                  </Badge>
                </div>
              </div>

              <code className="ds-server-card__cmd">{srv.startup_command}</code>
              <div className="ds-server-card__meta">
                <span>Port: {srv.expected_port || 'N/A'}</span>
                <span>PID: {srv.pid || '—'}</span>
                {srv.uptime_seconds != null && <span>Uptime: {Math.round(srv.uptime_seconds)}s</span>}
                {srv.last_response_time_ms != null && <span>Latency: {srv.last_response_time_ms}ms</span>}
              </div>

              {srv.port_conflict_pid && srv.status !== 'running' && (
                <div className="ds-banner ds-banner--warn">
                  Port {srv.expected_port} occupied by {srv.port_conflict_process || 'process'} (PID {srv.port_conflict_pid})
                </div>
              )}

              {srv.last_error && (
                <div className="ds-banner ds-banner--error">{srv.last_error}</div>
              )}

              <div className="ds-server-card__actions">
                {srv.status === 'running' ? (
                  <>
                    <Button variant="secondary" size="sm" onClick={() => handleStop(srv)}>
                      <Square size={12} /> Stop
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => handleRestart(srv)}>
                      <RotateCw size={12} /> Restart
                    </Button>
                  </>
                ) : (
                  <Button variant="primary" size="sm" onClick={() => handleStart(srv)}>
                    <Play size={12} /> Start
                  </Button>
                )}
                <Button variant="secondary" size="sm" onClick={() => handleHealthCheck(srv)}>
                  <Activity size={12} /> Check
                </Button>
                <Link to={`/servers/${srv.id}`} className="ds-btn ds-btn--secondary ds-btn--sm">
                  Details & Logs
                </Link>
                {srv.expected_port && srv.status === 'running' && (
                  <a
                    href={`http://${srv.host}:${srv.expected_port}/`}
                    target="_blank"
                    rel="noreferrer"
                    className="ds-btn ds-btn--ghost ds-btn--sm"
                  >
                    <ExternalLink size={12} />
                  </a>
                )}
                <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(srv)} title="Unregister Server">
                  <Trash2 size={13} />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={createOpen} title="Register Local Server" onClose={() => setCreateOpen(false)} maxWidth={600}>
        <form className="ds-server-form" onSubmit={handleCreateSubmit}>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Server Name</span>
              <input
                className="ds-input"
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                required
                placeholder="e.g. DevStation Frontend"
              />
            </label>
            <label className="ds-field">
              <span>Project (Optional)</span>
              <select
                className="ds-input"
                value={form.project_id}
                onChange={(e) => {
                  const idVal = e.target.value;
                  const proj = projects.find((p) => String(p.id) === idVal);
                  setForm((p) => ({
                    ...p,
                    project_id: idVal,
                    working_directory: p.working_directory || proj?.path || '',
                  }));
                }}
              >
                <option value="">None</option>
                {projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="ds-field">
            <span>Working Directory</span>
            <div className="ds-input-group">
              <input
                className="ds-input"
                value={form.working_directory}
                onChange={(e) => setForm((p) => ({ ...p, working_directory: e.target.value }))}
                required
                placeholder="d:\DevStation\frontend"
              />
              {window.devstationDesktop?.pickDirectory && (
                <Button type="button" variant="secondary" size="sm" onClick={handlePickFolder}>
                  Browse
                </Button>
              )}
            </div>
          </label>
          <label className="ds-field">
            <span>Startup Command</span>
            <input
              className="ds-input"
              value={form.startup_command}
              onChange={(e) => setForm((p) => ({ ...p, startup_command: e.target.value }))}
              required
              placeholder="npm run dev"
            />
          </label>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Server Type</span>
              <select
                className="ds-input"
                value={form.server_type}
                onChange={(e) => setForm((p) => ({ ...p, server_type: e.target.value }))}
              >
                <option value="custom">Custom</option>
                <option value="vite">Vite</option>
                <option value="nextjs">Next.js</option>
                <option value="node">Node.js</option>
                <option value="fastapi">FastAPI</option>
                <option value="django">Django</option>
                <option value="flask">Flask</option>
                <option value="laravel">Laravel</option>
              </select>
            </label>
            <label className="ds-field">
              <span>Expected Port</span>
              <input
                type="number"
                className="ds-input"
                value={form.expected_port}
                onChange={(e) => setForm((p) => ({ ...p, expected_port: e.target.value }))}
              />
            </label>
            <label className="ds-field">
              <span>Health Check Type</span>
              <select
                className="ds-input"
                value={form.health_check_type}
                onChange={(e) => setForm((p) => ({ ...p, health_check_type: e.target.value }))}
              >
                <option value="http">HTTP</option>
                <option value="https">HTTPS</option>
                <option value="tcp">TCP</option>
                <option value="none">None</option>
              </select>
            </label>
          </div>
          <label className="ds-field">
            <span>Health Check URL (Optional)</span>
            <input
              className="ds-input"
              value={form.health_check_url}
              onChange={(e) => setForm((p) => ({ ...p, health_check_url: e.target.value }))}
              placeholder="http://127.0.0.1:3000/health"
            />
          </label>
          <div className="ds-modal-actions">
            <Button type="button" variant="secondary" size="sm" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Register Server
            </Button>
          </div>
        </form>
      </Modal>

      <ServerDiscoveryModal
        open={discoveryOpen}
        candidates={candidates}
        discovering={discovering}
        onRefresh={handleDiscover}
        onClose={() => setDiscoveryOpen(false)}
        onRegisterCandidate={async (cand) => {
          const created = await createLocalServer({
            name: cand.suggested_name,
            project_id: cand.project_id,
            server_type: cand.server_type,
            working_directory: cand.working_directory,
            startup_command: cand.startup_command,
            expected_port: cand.expected_port,
            health_check_url: cand.health_check_url,
            health_check_type: 'http',
          });
          setServers((prev) => [...prev, created]);
          setCandidates((prev) =>
            prev.map((item) =>
              item.working_directory === cand.working_directory && item.startup_command === cand.startup_command
                ? { ...item, already_registered: true }
                : item
            )
          );
        }}
      />

      <Modal
        open={Boolean(portConflictModal)}
        title="Port Conflict Detected"
        onClose={() => setPortConflictModal(null)}
        maxWidth={500}
      >
        {portConflictModal && (
          <div className="ds-port-conflict">
            <p>{portConflictModal.diagnostic.message}</p>
            <div className="ds-banner ds-banner--warn">
              DevStation never terminates external processes automatically. Choose a clean port or stop the conflicting application yourself.
            </div>
            <div className="ds-modal-actions">
              <Button variant="secondary" size="sm" onClick={() => setPortConflictModal(null)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() =>
                  handleStart(portConflictModal.server, portConflictModal.diagnostic.alternative_port)
                }
              >
                Use Port {portConflictModal.diagnostic.alternative_port}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(confirmDelete)}
        title="Unregister Local Server?"
        message={`Remove "${confirmDelete?.name || ''}" from DevStation's server registry? Project files on disk will not be touched.`}
        confirmLabel="Unregister"
        onCancel={() => setConfirmDelete(null)}
        onConfirm={async () => {
          if (!confirmDelete) return;
          await deleteLocalServer(confirmDelete.id);
          setServers((prev) => prev.filter((s) => s.id !== confirmDelete.id));
          setConfirmDelete(null);
        }}
      />
    </div>
  );
}
