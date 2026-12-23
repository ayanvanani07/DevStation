import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  HardDrive,
  Lock,
  RefreshCw,
  RotateCcw,
  Search,
  Shield,
  Square,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import { fetchProcesses, stopOwnedProcess } from '../../services/terminalServerService';
import './ProcessesPorts.css';

const CATEGORIES = [
  { id: 'all', label: 'All' },
  { id: 'devstation', label: 'DevStation' },
  { id: 'development', label: 'Dev Tools' },
  { id: 'node', label: 'Node.js' },
  { id: 'python', label: 'Python' },
  { id: 'java', label: 'Java' },
  { id: 'docker', label: 'Docker' },
  { id: 'database', label: 'Database' },
];

const SORT_OPTIONS = [
  { id: 'cpu', label: 'CPU' },
  { id: 'memory', label: 'Memory' },
  { id: 'name', label: 'Name' },
];

function formatMemory(mb) {
  const num = Number(mb) || 0;
  if (num >= 1024) return `${(num / 1024).toFixed(2)} GB`;
  return `${num.toFixed(1)} MB`;
}

function getCpuLevel(pct) {
  if (pct >= 60) return 'is-high';
  if (pct >= 25) return 'is-med';
  return 'is-low';
}

function getCategoryClass(category) {
  const cat = String(category || '').toLowerCase();
  if (cat.includes('node')) return 'is-node';
  if (cat.includes('python')) return 'is-python';
  if (cat.includes('docker')) return 'is-docker';
  if (cat.includes('java')) return 'is-java';
  if (cat.includes('database') || cat.includes('db')) return 'is-database';
  if (cat.includes('dev')) return 'is-development';
  return '';
}

export function ProcessesPage() {
  const [data, setData] = useState({ total: 0, devstation_owned_count: 0, items: [] });
  const [category, setCategory] = useState('all');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('cpu');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [confirmStop, setConfirmStop] = useState(null);
  const [stopping, setStopping] = useState(false);
  const [autoSync, setAutoSync] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchProcesses({ category, search: search || undefined, sort_by: sortBy });
      setData(res);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setLoading(false);
    }
  }, [category, search, sortBy]);

  useEffect(() => {
    let active = true;
    fetchProcesses({ category, search: search || undefined, sort_by: sortBy })
      .then((res) => {
        if (!active) return;
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(normalizeApiError(err));
        setLoading(false);
      });

    if (!autoSync) {
      return () => {
        active = false;
      };
    }

    const timer = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      fetchProcesses({ category, search: search || undefined, sort_by: sortBy })
        .then((res) => {
          if (active && res) setData(res);
        })
        .catch(() => { });
    }, 10000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [category, search, sortBy, autoSync]);

  useLiveEvents((msg) => {
    if (msg?.type === 'monitoring.metrics' && msg.payload) {
      setData((prev) => ({
        ...prev,
        total: msg.payload.active_processes ?? prev.total,
        devstation_owned_count: msg.payload.devstation_processes ?? prev.devstation_owned_count,
      }));
    } else if (msg?.type?.startsWith('server.') || msg?.type?.startsWith('terminal.')) {
      fetchProcesses({ category, search: search || undefined, sort_by: sortBy })
        .then((res) => {
          if (res) setData(res);
        })
        .catch(() => { });
    }
  });

  async function handleConfirmStop() {
    if (!confirmStop) return;
    setStopping(true);
    setError(null);
    try {
      const res = await stopOwnedProcess(confirmStop.pid, false, 'Stopped via Process Manager');
      setNotice(res.message);
      setConfirmStop(null);
      await load();
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setStopping(false);
    }
  }

  const rows = useMemo(() => data.items || data.processes || [], [data]);

  const stats = useMemo(() => {
    const total = data.total || 0;
    const owned = data.devstation_owned_count || 0;
    const external = Math.max(0, total - owned);
    let totalMemMb = 0;
    let maxMemMb = 1;
    rows.forEach((p) => {
      const mem = Number(p.memory_mb) || 0;
      totalMemMb += mem;
      if (mem > maxMemMb) maxMemMb = mem;
    });
    return { total, owned, external, totalMemMb, maxMemMb };
  }, [data, rows]);

  const hasFilters = Boolean(search.trim() || category !== 'all');

  function handleResetFilters() {
    setSearch('');
    setCategory('all');
  }

  return (
    <div className="ds-pp-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Process Manager</h1>
          <p className="ds-page-subtitle">
            Monitor live OS &amp; development processes. Only DevStation-owned processes can be stopped here.
          </p>
        </div>
        <div className="ds-pp-header-actions">
          <button
            type="button"
            className={`ds-pp-live-btn ${autoSync ? 'is-on' : ''}`}
            onClick={() => setAutoSync((prev) => !prev)}
            aria-pressed={autoSync}
          >
            <span className="ds-pp-live-dot" aria-hidden="true" />
            <span>{autoSync ? 'Live Sync ON' : 'Live Sync OFF'}</span>
          </button>
          <Button variant="secondary" size="sm" onClick={load} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'ds-spin' : ''} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {error && (
        <div className="ds-pp-banner is-error" role="alert">
          <span className="ds-pp-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
          <button
            type="button"
            className="ds-pp-banner__close"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {notice && (
        <div className="ds-pp-banner is-info" role="status">
          <span className="ds-pp-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-pp-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      <div className="ds-pp-stats">
        <div className="ds-pp-stat is-info">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">Active Processes</span>
            <span className="ds-pp-stat__value">{stats.total}</span>
            <span className="ds-pp-stat__sub">OS &amp; dev runtimes</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Cpu size={17} />
          </span>
        </div>

        <div className="ds-pp-stat is-accent">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">DevStation Owned</span>
            <span className="ds-pp-stat__value">{stats.owned}</span>
            <span className="ds-pp-stat__sub">Stoppable from app</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Shield size={17} />
          </span>
        </div>

        <div className="ds-pp-stat">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">External / System</span>
            <span className="ds-pp-stat__value">{stats.external}</span>
            <span className="ds-pp-stat__sub">Read-only protection</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Lock size={17} />
          </span>
        </div>

        <div className="ds-pp-stat">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">Shown Memory</span>
            <span className="ds-pp-stat__value">{formatMemory(stats.totalMemMb)}</span>
            <span className="ds-pp-stat__sub">Sum across {rows.length} rows</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <HardDrive size={17} />
          </span>
        </div>
      </div>

      <div className="ds-pp-toolbar">
        <div className="ds-pp-toolbar__row">
          <div className="ds-pp-search-wrap">
            <Search size={14} className="ds-pp-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-pp-search-input"
              placeholder="Search process name, PID, or project..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search processes"
            />
            {search && (
              <button
                type="button"
                className="ds-pp-search-clear"
                onClick={() => setSearch('')}
                aria-label="Clear search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="ds-pp-toolbar__controls">
            <span className="ds-pp-sort-label">Sort</span>
            <div className="ds-pp-segmented" role="group" aria-label="Sort processes by">
              {SORT_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`ds-pp-seg-btn ${sortBy === opt.id ? 'is-active' : ''}`}
                  onClick={() => setSortBy(opt.id)}
                  aria-pressed={sortBy === opt.id}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {hasFilters && (
              <Button variant="ghost" size="sm" onClick={handleResetFilters}>
                <RotateCcw size={12} />
                <span>Clear</span>
              </Button>
            )}
          </div>
        </div>

        <div className="ds-pp-toolbar__subrow">
          <div className="ds-pp-segmented" role="group" aria-label="Filter by process category">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                className={`ds-pp-seg-btn ${category === cat.id ? 'is-active' : ''}`}
                onClick={() => setCategory(cat.id)}
                aria-pressed={category === cat.id}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <span className="ds-pp-count-meta">
            {rows.length} shown · sorted by {sortBy}
          </span>
        </div>
      </div>

      {loading ? (
        <LoadingSkeleton variant="table" count={6} label="Inspecting active OS processes..." />
      ) : (
        <Card
          title="Active Processes"
          subtitle={`${stats.total} total · ${stats.owned} managed by DevStation`}
        >
          {rows.length === 0 ? (
            <div className="ds-pp-empty">
              <span className="ds-pp-empty__icon" aria-hidden="true">
                <Cpu size={18} />
              </span>
              <p>
                {hasFilters
                  ? 'No processes match your current search or category filter.'
                  : 'No active processes reported.'}
              </p>
              {hasFilters && (
                <Button variant="secondary" size="sm" onClick={handleResetFilters}>
                  <RotateCcw size={12} />
                  <span>Clear Filters</span>
                </Button>
              )}
            </div>
          ) : (
            <div className="ds-pp-table-wrap">
              <table className="ds-pp-table">
                <thead>
                  <tr>
                    <th>Process</th>
                    <th>PID</th>
                    <th>Category</th>
                    <th>CPU %</th>
                    <th>Memory</th>
                    <th>Project</th>
                    <th>Ownership / Control</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((proc) => {
                    const isOwned = Boolean(proc.owned_by_devstation || proc.can_stop);
                    const isProtected = Boolean(
                      proc.is_protected ||
                      proc.category === 'system' ||
                      proc.pid === 0 ||
                      proc.pid === 4
                    );
                    const cpuVal = Number(proc.cpu_percent) || 0;
                    const cpuLevel = getCpuLevel(cpuVal);
                    const cpuBarWidth = Math.min(100, Math.max(cpuVal > 0 ? 3 : 0, cpuVal));
                    const memVal = Number(proc.memory_mb) || 0;
                    const memBarWidth = Math.min(
                      100,
                      Math.max(memVal > 0 ? 3 : 0, (memVal / stats.maxMemMb) * 100)
                    );

                    return (
                      <tr key={proc.pid} className={isOwned ? 'is-owned' : ''}>
                        <td>
                          <div className="ds-pp-name-row">
                            <span className="ds-pp-name">
                              <span
                                className={`ds-pp-name-icon ${isOwned ? 'is-owned' : ''}`}
                                aria-hidden="true"
                              >
                                <Cpu size={12} />
                              </span>
                              <strong>{proc.name}</strong>
                            </span>
                            {isOwned && <span className="ds-pp-owned-pill">DevStation</span>}
                          </div>
                          {proc.command_summary && (
                            <code className="ds-pp-cmd" title={proc.command_summary}>
                              {proc.command_summary}
                            </code>
                          )}
                        </td>
                        <td className="ds-pp-num ds-pp-muted">{proc.pid}</td>
                        <td>
                          <span className={`ds-pp-cat ${getCategoryClass(proc.category)}`}>
                            {proc.category}
                          </span>
                        </td>
                        <td>
                          <div className="ds-pp-metric">
                            <span className={`ds-pp-metric__val ${cpuLevel}`}>
                              {cpuVal.toFixed(1)}%
                            </span>
                            <div className="ds-pp-meter" aria-hidden="true">
                              <div
                                className={`ds-pp-meter__fill ${cpuLevel}`}
                                style={{ width: `${cpuBarWidth}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="ds-pp-metric" title={`${memVal.toFixed(1)} MB`}>
                            <span className="ds-pp-metric__val">{formatMemory(memVal)}</span>
                            <div className="ds-pp-meter" aria-hidden="true">
                              <div
                                className="ds-pp-meter__fill is-mem"
                                style={{ width: `${memBarWidth}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td>
                          {proc.project_name || <span className="ds-pp-muted">—</span>}
                        </td>
                        <td>
                          {isOwned ? (
                            <Button
                              variant="secondary"
                              size="sm"
                              className="ds-pp-stop-btn"
                              onClick={() => setConfirmStop(proc)}
                            >
                              <Square size={10} />
                              <span>Stop Owned</span>
                            </Button>
                          ) : (
                            <span className="ds-pp-ownership-pill">
                              {isProtected && <Lock size={10} aria-hidden="true" />}
                              <span>
                                {isProtected ? 'System Protected' : 'External (Read-only)'}
                              </span>
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      <ConfirmDialog
        open={Boolean(confirmStop)}
        title="Stop DevStation-Owned Process?"
        message={`Terminate ${confirmStop?.name || 'process'} (PID ${confirmStop?.pid || ''})?`}
        detail={
          confirmStop
            ? `Associated source: ${confirmStop.command_summary || 'DevStation managed child process'}. Unsaved state inside the child process will be lost.`
            : undefined
        }
        confirmLabel="Stop Process"
        busy={stopping}
        onCancel={() => setConfirmStop(null)}
        onConfirm={handleConfirmStop}
      />
    </div>
  );
}
