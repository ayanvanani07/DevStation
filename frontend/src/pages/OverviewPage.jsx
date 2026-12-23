import {
  Activity,
  AlertTriangle,
  Database,
  FolderGit2,
  HardDrive,
  Monitor,
  Play,
  RefreshCw,
  RotateCcw,
  Server,
  SlidersHorizontal,
  Terminal as TerminalIcon,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { useLiveEvents } from '../hooks/useLiveEvents';
import { getAgentRootUrl } from '../services/authSessionStore';
import { formatBytesPerSecond, monitoringService } from '../services/monitoringService';
import { fetchTerminalSessions } from '../services/terminalServerService';
import { ALL_NAV_ITEMS } from '../routes/navigation';
import './OverviewPage.css';

const DIAG_PREFS_KEY = 'devstation.overview.diagPrefs.v1';

const DIAG_METRIC_OPTIONS = [
  { id: 'cpu', label: 'CPU' },
  { id: 'memory', label: 'Memory' },
  { id: 'disk', label: 'Disk' },
  { id: 'network', label: 'Network I/O' },
  { id: 'processes', label: 'Processes' },
];

const DEFAULT_DIAG_PREFS = {
  mode: 'line', // 'line' | 'meter'
  metrics: ['cpu', 'memory', 'disk'],
};

function readDiagPrefs() {
  try {
    const raw = window.localStorage.getItem(DIAG_PREFS_KEY);
    if (!raw) return DEFAULT_DIAG_PREFS;
    const parsed = JSON.parse(raw);
    const validIds = new Set(DIAG_METRIC_OPTIONS.map((m) => m.id));
    const mode = parsed?.mode === 'meter' ? 'meter' : 'line';
    const metrics = Array.isArray(parsed?.metrics)
      ? parsed.metrics.filter((id) => validIds.has(id))
      : [];
    return {
      mode,
      metrics: metrics.length > 0 ? metrics : DEFAULT_DIAG_PREFS.metrics,
    };
  } catch {
    return DEFAULT_DIAG_PREFS;
  }
}

function formatUptime(seconds) {
  if (typeof seconds !== 'number') return '—';
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const totalMins = Math.floor(seconds / 60);
  if (totalMins < 60) return `${totalMins}m ${Math.floor(seconds % 60)}s`;
  const hours = Math.floor(totalMins / 60);
  if (hours < 24) return `${hours}h ${totalMins % 60}m`;
  const days = Math.floor(hours / 24);
  return `${days}d ${hours % 24}h`;
}

function formatMemoryPair(usedMb, totalMb) {
  if (typeof usedMb !== 'number' || typeof totalMb !== 'number' || totalMb <= 0) {
    return null;
  }
  if (totalMb >= 1024) {
    return `${(usedMb / 1024).toFixed(1)} / ${(totalMb / 1024).toFixed(1)} GB`;
  }
  return `${Math.round(usedMb)} / ${Math.round(totalMb)} MB`;
}

function getMeterClass(pct, useThreshold = true) {
  if (!useThreshold) return '';
  if (pct >= 90) return 'is-high';
  if (pct >= 75) return 'is-warn';
  return '';
}

function ArcMeter({ item }) {
  const clamped = Math.min(100, Math.max(0, Number(item.percent) || 0));
  const levelClass = getMeterClass(clamped, item.useThreshold);

  return (
    <div
      className="ds-gauge"
      role="meter"
      aria-label={item.label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped)}
      aria-valuetext={item.lineValue}
    >
      <div className="ds-gauge__svg-wrap">
        <svg viewBox="0 0 120 72" className="ds-gauge__svg" aria-hidden="true">
          <path d="M 14 62 A 46 46 0 0 1 106 62" className="ds-gauge__track" />
          <path
            d="M 14 62 A 46 46 0 0 1 106 62"
            pathLength="100"
            className={`ds-gauge__fill ${levelClass}`}
            style={{
              strokeDasharray: 100,
              strokeDashoffset: 100 - clamped,
              opacity: clamped > 0 ? 1 : 0,
            }}
          />
        </svg>
        <span className={`ds-gauge__value ${levelClass}`}>{item.gaugeValue}</span>
      </div>
      <span className="ds-gauge__label">{item.label}</span>
      {item.sub && (
        <span className="ds-gauge__sub mono" title={item.sub}>
          {item.sub}
        </span>
      )}
    </div>
  );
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
  const [diagPrefs, setDiagPrefs] = useState(readDiagPrefs);
  const [diagMenuOpen, setDiagMenuOpen] = useState(false);
  const [netPeakBps, setNetPeakBps] = useState(1024 * 1024);

  useEffect(() => {
    try {
      window.localStorage.setItem(DIAG_PREFS_KEY, JSON.stringify(diagPrefs));
    } catch {
      // Ignore storage failures in restricted contexts
    }
  }, [diagPrefs]);

  useEffect(() => {
    if (status !== 'connected') return undefined;
    let active = true;
    Promise.all([
      monitoringService.getDashboard().catch(() => null),
      fetchTerminalSessions(false).catch(() => null),
    ]).then(([dash, terms]) => {
      if (!active) return;
      if (dash) {
        setDashboardStats(dash);
        const combined =
          (dash.system?.network?.download_bps ?? 0) + (dash.system?.network?.upload_bps ?? 0);
        if (combined > 0) {
          setNetPeakBps((prev) => (combined > prev ? combined : prev));
        }
      }
      if (Array.isArray(terms)) {
        setTerminalCount(terms.filter((s) => s.live).length);
      }
    });
    return () => {
      active = false;
    };
  }, [status]);

  useLiveEvents((msg) => {
    if (!msg?.type) return;
    if (msg.type === 'monitoring.metrics' && msg.payload) {
      const p = msg.payload;
      const combined = (p.network_download_bps ?? 0) + (p.network_upload_bps ?? 0);
      if (combined > 0) {
        setNetPeakBps((prev) => (combined > prev ? combined : prev));
      }
      setDashboardStats((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          system: {
            ...prev.system,
            cpu: {
              ...prev.system?.cpu,
              utilization_percent: p.cpu_percent ?? prev.system?.cpu?.utilization_percent,
            },
            memory: {
              ...prev.system?.memory,
              utilization_percent: p.memory_percent ?? prev.system?.memory?.utilization_percent,
            },
            network: {
              ...prev.system?.network,
              upload_bps: p.network_upload_bps ?? prev.system?.network?.upload_bps,
              download_bps: p.network_download_bps ?? prev.system?.network?.download_bps,
            },
          },
          processes: {
            ...prev.processes,
            total: p.active_processes ?? prev.processes?.total,
            devstation_owned_count:
              p.devstation_processes ?? prev.processes?.devstation_owned_count,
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
  const cpuPct = Number(
    liveMetrics?.cpu_percent ??
      dashboardStats?.system?.cpu?.utilization_percent ??
      health?.system?.cpu_percent ??
      0
  );
  const memPct = Number(
    liveMetrics?.memory_percent ??
      dashboardStats?.system?.memory?.utilization_percent ??
      health?.system?.memory_percent ??
      0
  );
  const memTotalMb = health?.system?.memory_total_mb;
  const memUsedMb =
    liveMetrics?.memory_percent != null && typeof memTotalMb === 'number'
      ? (memPct / 100) * memTotalMb
      : health?.system?.memory_used_mb;
  const diskPct = Number(health?.system?.disk_percent ?? 0);
  const netUp = liveMetrics?.network_upload_bps ?? dashboardStats?.system?.network?.upload_bps;
  const netDown =
    liveMetrics?.network_download_bps ?? dashboardStats?.system?.network?.download_bps;
  const ownedProcs =
    liveMetrics?.devstation_processes ?? dashboardStats?.processes?.devstation_owned_count;
  const totalProcs = liveMetrics?.active_processes ?? dashboardStats?.processes?.total;
  const op = dashboardStats?.operational;
  const serversSummary = dashboardStats?.servers;
  const recentActivity = dashboardStats?.recent_activity || [];
  const activeAlerts = op?.active_alerts ?? 0;

  const diagItems = useMemo(() => {
    const memPair = formatMemoryPair(memUsedMb, memTotalMb);
    const hasNet = netDown != null || netUp != null;
    const netCombined = (netDown ?? 0) + (netUp ?? 0);
    const netPct = hasNet ? Math.min(100, (netCombined / Math.max(1, netPeakBps)) * 100) : 0;

    const hasProcs = totalProcs != null;
    const ownedVal = ownedProcs ?? 0;
    const totalVal = totalProcs ?? 0;
    const procPct = hasProcs && totalVal > 0 ? Math.min(100, (ownedVal / totalVal) * 100) : 0;

    const byId = {
      cpu: {
        id: 'cpu',
        label: 'CPU',
        percent: cpuPct,
        useThreshold: true,
        lineValue: `${cpuPct.toFixed(1)}%`,
        gaugeValue: `${Math.round(cpuPct)}%`,
        sub: 'utilization',
      },
      memory: {
        id: 'memory',
        label: 'Memory',
        percent: memPct,
        useThreshold: true,
        lineValue: memPair ? `${memPct.toFixed(1)}% (${memPair})` : `${memPct.toFixed(1)}%`,
        gaugeValue: `${Math.round(memPct)}%`,
        sub: memPair || 'utilization',
      },
      disk: {
        id: 'disk',
        label: 'Disk',
        percent: diskPct,
        useThreshold: true,
        lineValue: `${diskPct.toFixed(1)}%`,
        gaugeValue: `${Math.round(diskPct)}%`,
        sub: 'used space',
      },
      network: {
        id: 'network',
        label: 'Network I/O',
        percent: netPct,
        useThreshold: false,
        lineValue: hasNet
          ? `${formatBytesPerSecond(netDown || 0)} ↓ · ${formatBytesPerSecond(netUp || 0)} ↑`
          : '—',
        gaugeValue: hasNet ? formatBytesPerSecond(netCombined).replace('/s', '') : '—',
        sub: hasNet
          ? `${formatBytesPerSecond(netDown || 0)}↓ ${formatBytesPerSecond(netUp || 0)}↑`
          : 'no live sample',
      },
      processes: {
        id: 'processes',
        label: 'Processes',
        percent: procPct,
        useThreshold: false,
        lineValue: hasProcs ? `${ownedVal} / ${totalVal} owned` : '—',
        gaugeValue: hasProcs ? String(ownedVal) : '—',
        sub: hasProcs ? `of ${totalVal} OS` : 'unavailable',
      },
    };

    const ordered = DIAG_METRIC_OPTIONS.map((opt) => opt.id).filter((id) =>
      diagPrefs.metrics.includes(id)
    );
    return ordered.map((id) => byId[id]);
  }, [
    cpuPct,
    memPct,
    memUsedMb,
    memTotalMb,
    diskPct,
    netDown,
    netUp,
    netPeakBps,
    ownedProcs,
    totalProcs,
    diagPrefs.metrics,
  ]);

  const toggleDiagMetric = (id) => {
    setDiagPrefs((prev) => {
      const exists = prev.metrics.includes(id);
      if (exists && prev.metrics.length <= 1) return prev;
      const nextMetrics = exists
        ? prev.metrics.filter((m) => m !== id)
        : [...prev.metrics, id];
      return { ...prev, metrics: nextMetrics };
    });
  };

  const isDefaultPrefs =
    diagPrefs.mode === DEFAULT_DIAG_PREFS.mode &&
    diagPrefs.metrics.length === DEFAULT_DIAG_PREFS.metrics.length &&
    DEFAULT_DIAG_PREFS.metrics.every((m) => diagPrefs.metrics.includes(m));

  return (
    <div className="ds-overview">
      {status === 'error' && (
        <section className="ds-alert ds-alert--error" role="alert">
          <div className="ds-alert__content">
            <AlertTriangle size={16} className="ds-alert__icon" aria-hidden="true" />
            <div>
              <h2 className="ds-alert__title">Local Agent Connection Unavailable</h2>
              <p className="ds-alert__message">{error}</p>
            </div>
          </div>
          <div className="ds-alert__actions">
            {isDesktop ? (
              <Button
                variant="secondary"
                size="sm"
                onClick={restartDesktopAgent}
                disabled={restarting}
              >
                <RotateCcw size={13} />
                <span>{restarting ? 'Restarting...' : 'Restart Agent'}</span>
              </Button>
            ) : (
              <Link to="/settings" className="ds-btn ds-btn--secondary ds-btn--sm">
                <span>Configure / Pair Agent</span>
              </Link>
            )}
            <Button variant="primary" size="sm" onClick={retry}>
              <RefreshCw size={13} />
              <span>Retry</span>
            </Button>
          </div>
        </section>
      )}

      <div className="ds-overview__live-bar">
        <div className="ds-overview__live-status">
          <span
            className={`ds-overview__dot ${liveConnected ? 'is-online' : ''}`}
            aria-hidden="true"
          />
          <span>
            {liveConnected
              ? 'WebSocket stream active'
              : status === 'connected'
                ? 'Polling every 15s'
                : 'Waiting for local agent'}
          </span>
        </div>
        {lastChecked && (
          <span className="mono ds-overview__live-ts">
            {new Date(lastChecked).toLocaleTimeString()}
          </span>
        )}
      </div>

      <div className="ds-overview__summary-grid">
        <Card
          title="Agent Service"
          subtitle="FastAPI loopback daemon"
          action={<Server size={15} className="ds-overview__card-icon" aria-hidden="true" />}
        >
          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">
              Checking {getAgentRootUrl().replace(/^https?:\/\//i, '')}...
            </div>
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
                <dt>PID</dt>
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
          subtitle="SQLite persistence"
          action={<Database size={15} className="ds-overview__card-icon" aria-hidden="true" />}
        >
          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">Checking SQLite...</div>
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
            <div className="ds-overview__empty">Unavailable while agent is offline.</div>
          )}
        </Card>

        <Card
          title="Host Diagnostics"
          subtitle="Telemetry via psutil"
          action={
            <div className="ds-diag-controls">
              <div className="ds-diag-toggle" role="group" aria-label="Diagnostics display style">
                <button
                  type="button"
                  className={`ds-diag-toggle__btn ${diagPrefs.mode === 'line' ? 'is-active' : ''}`}
                  aria-pressed={diagPrefs.mode === 'line'}
                  onClick={() => setDiagPrefs((p) => ({ ...p, mode: 'line' }))}
                >
                  Line
                </button>
                <button
                  type="button"
                  className={`ds-diag-toggle__btn ${diagPrefs.mode === 'meter' ? 'is-active' : ''}`}
                  aria-pressed={diagPrefs.mode === 'meter'}
                  onClick={() => setDiagPrefs((p) => ({ ...p, mode: 'meter' }))}
                >
                  Meter
                </button>
              </div>
              <button
                type="button"
                className={`ds-diag-cfg-btn ${diagMenuOpen ? 'is-active' : ''}`}
                aria-expanded={diagMenuOpen}
                aria-controls="ds-diag-config"
                aria-label="Choose displayed metrics"
                title="Choose displayed metrics"
                onClick={() => setDiagMenuOpen((prev) => !prev)}
              >
                <SlidersHorizontal size={13} aria-hidden="true" />
              </button>
            </div>
          }
        >
          {diagMenuOpen && (
            <div id="ds-diag-config" className="ds-diag-config">
              <div className="ds-diag-config__options">
                {DIAG_METRIC_OPTIONS.map((opt) => {
                  const checked = diagPrefs.metrics.includes(opt.id);
                  const locked = checked && diagPrefs.metrics.length <= 1;
                  return (
                    <label
                      key={opt.id}
                      className={`ds-diag-check ${locked ? 'is-locked' : ''}`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={locked}
                        onChange={() => toggleDiagMetric(opt.id)}
                      />
                      <span>{opt.label}</span>
                    </label>
                  );
                })}
              </div>
              {!isDefaultPrefs && (
                <button
                  type="button"
                  className="ds-diag-reset"
                  onClick={() => setDiagPrefs(DEFAULT_DIAG_PREFS)}
                >
                  Reset
                </button>
              )}
            </div>
          )}

          {status === 'loading' && !health ? (
            <div className="ds-overview__loading">Reading metrics...</div>
          ) : health?.system ? (
            <>
              {diagPrefs.mode === 'line' ? (
                <dl className="ds-kv-list">
                  {diagItems.map((item) => {
                    const clamped = Math.min(100, Math.max(0, Number(item.percent) || 0));
                    return (
                      <div key={item.id} className="ds-kv-list__metric">
                        <div className="ds-kv-list__row">
                          <dt>{item.label}</dt>
                          <dd className="mono">{item.lineValue}</dd>
                        </div>
                        <div
                          className="ds-meter"
                          role="meter"
                          aria-label={item.label}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-valuenow={Math.round(clamped)}
                          aria-valuetext={item.lineValue}
                        >
                          <div
                            className={`ds-meter__fill ${getMeterClass(
                              clamped,
                              item.useThreshold
                            )}`}
                            style={{ width: `${clamped}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </dl>
              ) : (
                <div className="ds-gauge-grid">
                  {diagItems.map((item) => (
                    <ArcMeter key={item.id} item={item} />
                  ))}
                </div>
              )}

              {health.system.python_version && (
                <div className="ds-diag-footer">
                  <span>Python</span>
                  <span className="mono ds-diag-footer__val">{health.system.python_version}</span>
                </div>
              )}
            </>
          ) : (
            <div className="ds-overview__empty">Unavailable while agent is offline.</div>
          )}
        </Card>

        <Card
          title="Desktop Runtime"
          subtitle="Electron shell & preload"
          action={<Monitor size={15} className="ds-overview__card-icon" aria-hidden="true" />}
        >
          <dl className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Environment</dt>
              <dd>
                <Badge variant={isDesktop ? 'active' : 'muted'}>
                  {isDesktop ? 'Electron Desktop' : 'Browser'}
                </Badge>
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Electron</dt>
              <dd className="mono">{desktopInfo?.electronVersion || 'N/A'}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Lifecycle</dt>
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
              <span>Projects</span>
              <FolderGit2 size={13} aria-hidden="true" />
            </div>
            <div className="ds-stat-tile__val">{op?.projects_total ?? 0}</div>
          </Link>

          <Link to="/servers" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Servers Running</span>
              <Play size={13} aria-hidden="true" />
            </div>
            <div className="ds-stat-tile__val">
              {serversSummary?.running_count ?? 0}
              <span className="ds-stat-tile__sub"> / {serversSummary?.total ?? 0}</span>
            </div>
          </Link>

          <Link to="/terminal" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Active Terminals</span>
              <TerminalIcon size={13} aria-hidden="true" />
            </div>
            <div className="ds-stat-tile__val">{terminalCount ?? 0}</div>
          </Link>

          <Link to="/processes" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Processes</span>
              <Activity size={13} aria-hidden="true" />
            </div>
            <div className="ds-stat-tile__val">
              {ownedProcs ?? 0}
              <span className="ds-stat-tile__sub"> / {totalProcs ?? 0}</span>
            </div>
          </Link>

          <Link to="/monitoring/alerts" className="ds-stat-tile">
            <div className="ds-stat-tile__head">
              <span>Active Alerts</span>
              <AlertTriangle size={13} aria-hidden="true" />
            </div>
            <div className={`ds-stat-tile__val ${activeAlerts > 0 ? 'has-alerts' : ''}`}>
              {activeAlerts}
              <span className="ds-stat-tile__sub"> ({op?.unread_alerts ?? 0} unread)</span>
            </div>
          </Link>
        </div>
      )}

      {recentActivity.length > 0 && (
        <Card
          title="Recent Activity"
          action={
            <Link to="/monitoring/activity" className="ds-table__link">
              View all
            </Link>
          }
        >
          <div className="ds-activity-feed">
            {recentActivity.slice(0, 6).map((evt) => (
              <div key={evt.uid} className="ds-activity-feed__row">
                <div className="ds-activity-feed__left">
                  <Badge variant="neutral">{evt.source_module}</Badge>
                  <span className="ds-activity-feed__title" title={evt.title}>
                    {evt.title}
                  </span>
                </div>
                <span className="mono ds-activity-feed__time">
                  {evt.created_at ? new Date(evt.created_at).toLocaleTimeString() : '—'}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card
        title="Modules"
        action={<HardDrive size={15} className="ds-overview__card-icon" aria-hidden="true" />}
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
                  <td className="ds-table__nowrap">
                    <Link to={item.path} className="ds-table__link">
                      {item.label}
                    </Link>
                  </td>
                  <td className="ds-table__desc">{item.description}</td>
                  <td className="mono ds-table__nowrap">Phase {item.phase}</td>
                  <td className="ds-table__nowrap">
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
