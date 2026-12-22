import { AlertTriangle, Cpu, Database, HardDrive, Monitor, RefreshCw, RotateCcw, Server } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ALL_NAV_ITEMS } from '../routes/navigation';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { StatusIndicator } from '../components/ui/StatusIndicator';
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
    restarting,
    retry,
    restartDesktopAgent,
  } = agentState;

  const isDesktop = Boolean(desktopInfo);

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
              <div className="ds-kv-list__row">
                <dt>CPU Usage</dt>
                <dd className="mono">{health.system.cpu_percent}%</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Memory</dt>
                <dd className="mono">
                  {health.system.memory_percent}% ({Math.round(health.system.memory_used_mb)} /{' '}
                  {Math.round(health.system.memory_total_mb)} MB)
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Disk Usage</dt>
                <dd className="mono">{health.system.disk_percent}%</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Python</dt>
                <dd className="mono">{health.system.python_version}</dd>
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

      <Card
        title="Module Readiness & Roadmap"
        subtitle="Shell, Projects & Workspaces, Environment Manager, Git Management, API Workbench, Database Management, Hosting, Docker, Testing & Quality, Documentation & Utilities, Workflow Automation, and Monitoring & Activity are active."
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
