import {
  Activity,
  AlertTriangle,
  Cpu,
  Database,
  FolderGit2,
  HardDrive,
  Monitor,
  Play,
  RefreshCw,
  RotateCcw,
  Server,
  Terminal as TerminalIcon,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { useLiveEvents } from '../hooks/useLiveEvents';
import { formatBytesPerSecond, monitoringService } from '../services/monitoringService';
import { fetchTerminalSessions } from '../services/terminalServerService';
import { ALL_NAV_ITEMS } from '../routes/navigation';
import './OverviewPage.css';

function formatUptime(seconds) {
  if (typeof seconds !== 'number') return '—';
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const mins = Math.floor(seconds / 60);
  const rem = Math.floor(seconds % 60);
  return `${mins}m ${rem}s`;
}

export function OverviewPage({ agentState }) {
  const {
    status,
    health,
    version,
    error,
    lastChecked,
    desktopInfo,
    desktopAgentState,
    liveConnected,
    liveMetrics,
    restarting,
    retry,
    restartDesktopAgent,
  } = agentState;

  const [dashboardStats, setDashboardStats] = useState(null);
  const [terminalCount, setTerminalCount] = useState(null);

  // Initial quiet load of workspace & runtime statistics (never blocks or flickers main cards)
  useEffect(() => {
    if (status !== 'connected') return undefined;
    let active = true;
    Promise.all([
      monitoringService.getDashboard().catch(() => null),
      fetchTerminalSessions(false).catch(() => null),
    ]).then(([dash, terms]) => {
      if (!active) return;
      if (dash) setDashboardStats(dash);
      if (Array.isArray(terms)) {
        setTerminalCount(terms.filter((s) => s.live).length);
      }
    });
    return () => {
      active = false;
    };
  }, [status]);

  // Incrementally patch live statistics from shared /ws/v1/events without triggering page reloads
  useLiveEvents((msg) => {
    if (!msg?.type) return;
    if (msg.type === 'monitoring.metrics' && msg.payload) {
      const p = msg.payload;
      setDashboardStats((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          system: {
            ...prev.system,
            cpu: { ...prev.system?.cpu, utilization_percent: p.cpu_percent ?? prev.system?.cpu?.utilization_percent },
            memory: { ...prev.system?.memory, utilization_percent: p.memory_percent ?? prev.system?.memory?.utilization_percent },
            network: {
              ...prev.system?.network,
              upload_bps: p.network_upload_bps ?? prev.system?.network?.upload_bps,
              download_bps: p.network_download_bps ?? prev.system?.network?.download_bps,
            },
          },
          processes: {
            ...prev.processes,
            total: p.active_processes ?? prev.processes?.total,
            devstation_owned_count: p.devstation_processes ?? prev.processes?.devstation_owned_count,
          },
        };
      });
    } else if (msg.type === 'monitoring.activity' && msg.payload) {
      const item = {
        uid: `event:${msg.payload.id}`,
        source_module: msg.payload.source_module,
        event_type: msg.payload.event_type,
        severity: msg.payload.severity,
        title: msg.payload.title,
        message: msg.payload.title,
        status: msg.payload.status,
        created_at: msg.payload.created_at,
      };
      setDashboardStats((prev) => {
        if (!prev) return prev;
        const existing = (prev.recent_activity || []).filter((a) => a.uid !== item.uid);
        return {
          ...prev,
          recent_activity: [item, ...existing].slice(0, 6),
        };
      });
    } else if (msg.type.startsWith('server.')) {
      monitoringService
        .listServers()
        .then((srvRes) => {
          setDashboardStats((prev) => (prev ? { ...prev, servers: srvRes } : prev));
        })
        .catch(() => {});
    } else if (msg.type.startsWith('terminal.')) {
      fetchTerminalSessions(false)
        .then((terms) => {
          if (Array.isArray(terms)) {
            setTerminalCount(terms.filter((s) => s.live).length);
          }
        })
        .catch(() => {});
    } else if (msg.type === 'monitoring.alert') {
      monitoringService
        .getDashboard()
        .then((dash) => setDashboardStats(dash))
        .catch(() => {});
    }
  });

  const isDesktop = Boolean(desktopInfo);
  const netUp = liveMetrics?.network_upload_bps ?? dashboardStats?.system?.network?.upload_bps;
  const netDown = liveMetrics?.network_download_bps ?? dashboardStats?.system?.network?.download_bps;
  const ownedProcs = liveMetrics?.devstation_processes ?? dashboardStats?.processes?.devstation_owned_count;
  const totalProcs = liveMetrics?.active_processes ?? dashboardStats?.processes?.total;
  const op = dashboardStats?.operational;
  const serversSummary = dashboardStats?.servers;
  const recentActivity = dashboardStats?.recent_activity || [];

  return (
    <div className="ds-overview">
      {status === 'error' && (
        <section className="ds-alert ds-alert--error" role="alert">
          <div className="ds-alert__content">
            <AlertTriangle size={18} className="ds-alert__icon" />
            <div>
              <h2 className="ds-alert__title">Local Agent Connection Unavailable</h2>
              <p className="ds-alert__message">{error}</p>
            </div>
          </div>
          <div className="ds-alert__actions">
            {isDesktop && (
              <Button
                variant="secondary"
                size="sm"
                onClick={restartDesktopAgent}
                disabled={restarting}
              >
                <RotateCcw size={13} />
                <span>{restarting ? 'Restarting Agent...' : 'Restart Agent'}</span>
              </Button>
            )}
            <Button variant="primary" size="sm" onClick={retry}>
              <RefreshCw size={13} />
              <span>Retry Connection</span>
            </Button>
          </div>
        </section>
      )}

      <div className="ds-overview__live-bar">
        <div className="ds-overview__live-status">
          <span className={`ds-dot ${liveConnected ? 'ds-dot--online' : ''}`} />
          <span>
            {liveConnected
              ? 'Real-time WebSocket stream active · updates automatically without refreshing'
              : status === 'connected'
                ? 'Agent connected · syncing silently every 15s'
                : 'Waiting for agent connection'}
          </span>
        </div>
        {lastChecked && (
          <span className="mono ds-overview__live-ts">
            Updated {new Date(lastChecked).toLocaleTimeString()}
          </span>
        )}
      </div>

      <div className="ds-overview__summary-grid">
        <Card
          title="Agent Service"
          subtitle="FastAPI loopback daemon"
          action={<Server size={16} className="ds-overview__card-icon" />}
        >
          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">Checking http://127.0.0.1:8765/api/v1/health...</div>
          ) : health ? (
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>Status</dt>
                <dd>
                  <StatusIndicator
                    state={health.status === 'healthy' ? 'connected' : 'error'}
                    label={health.status}
                  />
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Version</dt>
                <dd className="mono">
                  {health.version} ({version?.api_prefix || '/api/v1'})
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Process PID</dt>
                <dd className="mono">{health.pid}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Uptime</dt>
                <dd className="mono">{formatUptime(health.uptime_seconds)}</dd>
              </div>
            </dl>
          ) : (
            <div className="ds-overview__empty">Not connected to local agent.</div>
          )}
        </Card>

        <Card
          title="Local Storage"
          subtitle="SQLite persistence layer"
          action={<Database size={16} className="ds-overview__card-icon" />}
        >
          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">Inspecting SQLite connection...</div>
          ) : health?.database ? (
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>Connection</dt>
                <dd>
                  <Badge variant={health.database.connected ? 'active' : 'error'}>
                    {health.database.connected ? 'Connected' : 'Disconnected'}
                  </Badge>
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Engine</dt>
                <dd className="mono">{health.database.dialect}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Data Directory</dt>
                <dd className="mono ds-truncate" title={health.data_dir}>
                  {health.data_dir}
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Database File</dt>
                <dd className="mono ds-truncate" title={health.database.path}>
                  {health.database.path}
                </dd>
              </div>
            </dl>
          ) : (
            <div className="ds-overview__empty">Database status unavailable while agent is offline.</div>
          )}
        </Card>

        <Card
          title="Host Diagnostics"
          subtitle="Live system metrics via psutil"
          action={<Cpu size={16} className="ds-overview__card-icon" />}
        >
          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">Reading host telemetry...</div>
          ) : health?.system ? (
            <dl className="ds-kv-list">
              <div className="ds-kv-list__metric">
                <div className="ds-kv-list__row">
                  <dt>CPU Usage</dt>
                  <dd className="mono">{health.system.cpu_percent}%</dd>
                </div>
                <div className="ds-meter">
                  <div
                    className="ds-meter__fill"
                    style={{ width: `${Math.min(100, Number(health.system.cpu_percent) || 0)}%` }}
                  />
                </div>
              </div>
              <div className="ds-kv-list__metric">
                <div className="ds-kv-list__row">
                  <dt>Memory</dt>
                  <dd className="mono">
                    {health.system.memory_percent}% ({Math.round(health.system.memory_used_mb)} /{' '}
                    {Math.round(health.system.memory_total_mb)} MB)
                  </dd>
                </div>
                <div className="ds-meter">
                  <div
                    className="ds-meter__fill"
                    style={{ width: `${Math.min(100, Number(health.system.memory_percent) || 0)}%` }}
                  />
                </div>
              </div>
              <div className="ds-kv-list__metric">
                <div className="ds-kv-list__row">
                  <dt>Disk Usage</dt>
                  <dd className="mono">{health.system.disk_percent}%</dd>
                </div>
                <div className="ds-meter">
                  <div
                    className="ds-meter__fill"
                    style={{ width: `${Math.min(100, Number(health.system.disk_percent) || 0)}%` }}
                  />
                </div>
              </div>
              <div className="ds-kv-list__row">
                <dt>Net I/O / Python</dt>
                <dd className="mono">
                  {netDown != null
                    ? `${formatBytesPerSecond(netDown)} ↓ · ${formatBytesPerSecond(netUp || 0)} ↑`
                    : health.system.python_version}
                </dd>
              </div>
            </dl>
          ) : (
            <div className="ds-overview__empty">Host telemetry unavailable while agent is offline.</div>
          )}
        </Card>

        <Card
          title="Desktop Runtime"
          subtitle="Electron shell & preload bridge"
          action={<Monitor size={16} className="ds-overview__card-icon" />}
        >
          <dl className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Environment</dt>
              <dd>
                <Badge variant={isDesktop ? 'active' : 'muted'}>
                  {isDesktop ? 'Electron Desktop' : 'Browser Renderer'}
                </Badge>
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Electron</dt>
              <dd className="mono">{desktopInfo?.electronVersion || 'N/A'}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Agent Lifecycle</dt>
              <dd className="mono">
                {isDesktop
                  ? desktopAgentState?.managedByDesktop
                    ? 'Managed by Electron'
                    : 'External / Attached'
                  : 'Standalone HTTP'}
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Last Checked</dt>
              <dd className="mono">
                {lastChecked ? new Date(lastChecked).toLocaleTimeString() : '—'}
              </dd>
            </div>
          </dl>
        </Card>
      </div>

      {dashboardStats && (
        <div className="ds-overview__stats-grid">
          <Link to="/projects" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Registered Projects</span>
              <FolderGit2 size={14} />
            </div>
            <div className="ds-stat-tile__val">{op?.projects_total ?? 0}</div>
          </Link>

          <Link to="/servers" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Local Servers Running</span>
              <Play size={14} />
            </div>
            <div className="ds-stat-tile__val">
              {serversSummary?.running_count ?? 0}
              <span className="ds-stat-tile__sub"> / {serversSummary?.total ?? 0}</span>
            </div>
          </Link>

          <Link to="/terminal" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Active Terminals</span>
              <TerminalIcon size={14} />
            </div>
            <div className="ds-stat-tile__val">{terminalCount ?? 0}</div>
          </Link>

          <Link to="/processes" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Processes (Owned / OS)</span>
              <Activity size={14} />
            </div>
            <div className="ds-stat-tile__val">
              {ownedProcs ?? 0}
              <span className="ds-stat-tile__sub"> / {totalProcs ?? 0}</span>
            </div>
          </Link>

          <Link to="/monitoring/alerts" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Active Alerts</span>
              <AlertTriangle size={14} />
            </div>
            <div className="ds-stat-tile__val">
              {op?.active_alerts ?? 0}
              <span className="ds-stat-tile__sub"> ({op?.unread_alerts ?? 0} unread)</span>
            </div>
          </Link>
        </div>
      )}

      {recentActivity.length > 0 && (
        <Card
          title="Live Recent Activity"
          subtitle="Real-time operational events streamed from DevStation modules"
          action={<Link to="/monitoring/activity" className="ds-table__link">View All</Link>}
        >
          <div className="ds-activity-feed">
            {recentActivity.slice(0, 6).map((evt) => (
              <div key={evt.uid} className="ds-activity-feed__row">
                <div className="ds-activity-feed__left">
                  <Badge variant="neutral">{evt.source_module}</Badge>
                  <span>{evt.title}</span>
                </div>
                <span className="mono ds-muted">
                  {evt.created_at ? new Date(evt.created_at).toLocaleTimeString() : '—'}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card
        title="Module Readiness & Roadmap"
        subtitle="Shell, Projects & Workspaces, Environment, Terminal & Local Servers, Git, API Workbench, Databases, Hosting, Docker, Testing & Quality, Documentation & Utilities, Automation, Monitoring, and Web Pairing are active."
        action={<HardDrive size={16} className="ds-overview__card-icon" />}
      >
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Module</th>
                <th>Purpose</th>
                <th>Phase</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {ALL_NAV_ITEMS.map((item) => (
                <tr key={item.id}>
                  <td>
                    <Link to={item.path} className="ds-table__link">
                      {item.label}
                    </Link>
                  </td>
                  <td className="ds-table__desc">{item.description}</td>
                  <td className="mono">Phase {item.phase}</td>
                  <td>
                    <Badge variant={item.implemented ? 'active' : 'muted'}>
                      {item.implemented ? 'Active' : 'Planned'}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
