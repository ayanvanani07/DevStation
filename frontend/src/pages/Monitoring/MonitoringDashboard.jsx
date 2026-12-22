import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, AlertTriangle, RefreshCw, Zap } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { getWsAuthToken } from '../../services/authSessionStore';
import {
  formatBytesPerSecond,
  formatDurationSeconds,
  healthVariant,
  monitoringService,
  resolveWsMonitoringUrl,
} from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function MonitoringDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sampling, setSampling] = useState(false);
  const [error, setError] = useState('');
  const [wsLive, setWsLive] = useState(false);

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      const next = await monitoringService.getDashboard();
      setData(next);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSampleNow() {
    setSampling(true);
    setError('');
    try {
      await monitoringService.sampleNow();
      const next = await monitoringService.getDashboard();
      setData(next);
    } catch (err) {
      setError(err.message);
    } finally {
      setSampling(false);
    }
  }

  useEffect(() => {
    let active = true;
    monitoringService
      .getDashboard()
      .then((res) => {
        if (active) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message);
          setLoading(false);
        }
      });

    let socket = null;
    try {
      if (typeof WebSocket !== 'undefined') {
        socket = new WebSocket(resolveWsMonitoringUrl());
        socket.onopen = () => {
          if (active) setWsLive(true);
        };
        socket.onclose = () => {
          if (active) setWsLive(false);
        };
        socket.onmessage = (evt) => {
          if (!active) return;
          try {
            const msg = JSON.parse(evt.data);
            if (msg?.type === 'auth.required') {
              const token = getWsAuthToken();
              if (token && socket && socket.readyState === 1) {
                socket.send(JSON.stringify({ type: 'auth', token }));
              }
              return;
            }
            if (msg?.type === 'monitoring.metrics' && msg.payload) {
              setData((prev) => {
                if (!prev) return prev;
                return {
                  ...prev,
                  system: {
                    ...prev.system,
                    captured_at: msg.payload.captured_at || prev.system.captured_at,
                    cpu: {
                      ...prev.system.cpu,
                      utilization_percent: msg.payload.cpu_percent ?? prev.system.cpu.utilization_percent,
                    },
                    memory: {
                      ...prev.system.memory,
                      utilization_percent: msg.payload.memory_percent ?? prev.system.memory.utilization_percent,
                      used_mb: msg.payload.memory_used_mb ?? prev.system.memory.used_mb,
                    },
                    network: {
                      ...prev.system.network,
                      upload_bps: msg.payload.network_upload_bps ?? prev.system.network.upload_bps,
                      download_bps: msg.payload.network_download_bps ?? prev.system.network.download_bps,
                    },
                  },
                };
              });
            }
          } catch {
            // Ignore malformed socket frames
          }
        };
      }
    } catch {
      // WebSocket optional when offline or in test env
    }

    return () => {
      active = false;
      if (socket && socket.readyState <= 1) {
        socket.close();
      }
    };
  }, []);

  const sys = data?.system;
  const health = data?.health;
  const op = data?.operational;
  const docker = data?.docker;
  const servers = data?.servers;

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Monitoring & Activity</h1>
          <p className="mon-subtitle">
            Real-time host resources, DevStation component health, processes, containers, and operational history.
          </p>
        </div>
        <div className="mon-actions">
          <Badge variant={wsLive ? 'success' : 'default'}>
            {wsLive ? 'Live Stream Active' : 'Polling Ready'}
          </Badge>
          <Button variant="secondary" size="sm" onClick={handleSampleNow} disabled={sampling}>
            <Zap size={14} />
            <span>{sampling ? 'Sampling...' : 'Sample Now'}</span>
          </Button>
          <Button variant="primary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
          </Button>
        </div>
      </div>

      <MonitoringNav />

      {error && (
        <div className="mon-error" role="alert">
          {error}
        </div>
      )}

      {data && sys && (
        <>
          <div className="mon-kpi-grid">
            <div className="mon-kpi-card">
              <span className="mon-kpi-label">CPU Utilization</span>
              <span className="mon-kpi-value">{sys.cpu.utilization_percent.toFixed(1)}%</span>
              <div className="mon-bar">
                <div className="mon-bar-fill" style={{ width: `${Math.min(100, sys.cpu.utilization_percent)}%` }} />
              </div>
              <span className="mon-kpi-meta">
                {sys.cpu.logical_cores} logical cores · {sys.host.architecture}
              </span>
            </div>

            <div className="mon-kpi-card">
              <span className="mon-kpi-label">Memory Usage</span>
              <span className="mon-kpi-value">{sys.memory.utilization_percent.toFixed(1)}%</span>
              <div className="mon-bar">
                <div className="mon-bar-fill" style={{ width: `${Math.min(100, sys.memory.utilization_percent)}%` }} />
              </div>
              <span className="mon-kpi-meta">
                {Math.round(sys.memory.used_mb)} / {Math.round(sys.memory.total_mb)} MB
              </span>
            </div>

            <div className="mon-kpi-card">
              <span className="mon-kpi-label">Primary Storage</span>
              <span className="mon-kpi-value">{sys.primary_disk_percent.toFixed(1)}%</span>
              <div className="mon-bar">
                <div className="mon-bar-fill" style={{ width: `${Math.min(100, sys.primary_disk_percent)}%` }} />
              </div>
              <span className="mon-kpi-meta">
                {sys.drives[0] ? `${sys.drives[0].free_gb} GB free on ${sys.drives[0].mountpoint}` : 'No drives inspected'}
              </span>
            </div>

            <div className="mon-kpi-card">
              <span className="mon-kpi-label">Network Throughput</span>
              <span className="mon-kpi-value">{formatBytesPerSecond(sys.network.download_bps)}</span>
              <span className="mon-kpi-meta">
                Up: {formatBytesPerSecond(sys.network.upload_bps)} · Uptime {formatDurationSeconds(sys.host.uptime_seconds)}
              </span>
            </div>
          </div>

          <div className="mon-grid-2">
            <Card
              title="DevStation Component Health"
              subtitle={`Overall: ${health.overall_status} · Agent PID ${health.agent_pid}`}
              action={<Badge variant={healthVariant(health.overall_status)}>{health.overall_status}</Badge>}
            >
              <div className="mon-list">
                {health.components.map((comp) => (
                  <div className="mon-row" key={comp.component_id}>
                    <div>
                      <div className="mon-row-title">{comp.name}</div>
                      <div className="mon-row-meta">{comp.summary}</div>
                    </div>
                    <Badge variant={healthVariant(comp.status)}>{comp.status}</Badge>
                  </div>
                ))}
              </div>
            </Card>

            <Card
              title="Active Alerts & Notifications"
              subtitle={`${op.active_alerts} active · ${op.unread_alerts} unread`}
              action={
                <Link to="/monitoring/alerts" className="mon-subnav-link">
                  Manage Alerts
                </Link>
              }
            >
              {data.active_alerts.length === 0 ? (
                <div className="mon-notice">
                  No active resource or infrastructure warnings right now.
                </div>
              ) : (
                <div className="mon-list">
                  {data.active_alerts.map((alert) => (
                    <div className="mon-row" key={alert.id}>
                      <div>
                        <div className="mon-row-title">
                          <AlertTriangle size={13} style={{ marginRight: 6 }} />
                          {alert.title}
                        </div>
                        <div className="mon-row-meta">{alert.message}</div>
                      </div>
                      <Badge variant={healthVariant(alert.severity)}>
                        {alert.severity} ×{alert.occurrence_count}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <div className="mon-grid-2">
            <Card
              title="Operational Summary (Phases 2–12)"
              subtitle="Live cross-module telemetry across your workspace"
            >
              <div className="mon-list">
                <div className="mon-row">
                  <span className="mon-row-title">Registered Projects & DB Profiles</span>
                  <span className="mon-mono">
                    {op.projects_total} projects · {op.database_connections_total} DB connections
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">Docker Engine</span>
                  <span className="mon-mono">
                    {docker.daemon_running
                      ? `${docker.running_count} running / ${docker.total_count} total containers`
                      : docker.health_status}
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">Managed Local Servers (Phase 4)</span>
                  <span className="mon-mono">
                    {servers.phase4_implemented ? `${servers.running_count} running` : 'Phase 4 Planned (0 servers)'}
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">API Workbench (24h)</span>
                  <span className="mon-mono">
                    {op.api_requests_24h} requests · {op.api_failures_24h} failed
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">Tests, Deployments & Workflows</span>
                  <span className="mon-mono">
                    {op.test_runs_recent} tests · {op.deployments_recent} deploys · {op.active_workflows} active workflows
                  </span>
                </div>
              </div>
            </Card>

            <Card
              title="Recent Activity Feed"
              subtitle="Latest events across Git, API, DB, Hosting, Quality, and Automation"
              action={
                <Link to="/monitoring/activity" className="mon-subnav-link">
                  Full Timeline
                </Link>
              }
            >
              {data.recent_activity.length === 0 ? (
                <div className="mon-notice">No operational activity recorded yet.</div>
              ) : (
                <div className="mon-list">
                  {data.recent_activity.slice(0, 6).map((item) => (
                    <div className="mon-row" key={item.uid}>
                      <div>
                        <div className="mon-row-title">
                          <Activity size={13} style={{ marginRight: 6 }} />
                          {item.title}
                        </div>
                        <div className="mon-row-meta">
                          [{item.source_module}] {item.message}
                        </div>
                      </div>
                      <Badge variant={healthVariant(item.severity)}>{item.status}</Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
