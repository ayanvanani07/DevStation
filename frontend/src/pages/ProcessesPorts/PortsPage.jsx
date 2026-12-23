import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  CheckCircle2,
  Copy,
  Globe,
  Lock,
  Network,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  ShieldCheck,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import { checkPortConflict, fetchListeningPorts } from '../../services/terminalServerService';
import './ProcessesPorts.css';

const QUICK_PROBE_PORTS = [3000, 5173, 8000, 8080, 5432, 6379];

function getProtocolClass(protocol) {
  const p = String(protocol || '').toUpperCase();
  if (p.startsWith('TCP')) return 'is-tcp';
  if (p.startsWith('UDP')) return 'is-udp';
  return 'is-other';
}

function getBindMeta(address) {
  const clean = String(address || '').trim();
  if (clean === '127.0.0.1' || clean === '::1' || clean === '[::1]' || clean === 'localhost') {
    return { label: 'Local', isExposed: false };
  }
  if (clean === '0.0.0.0' || clean === '::' || clean === '[::]' || clean === '*') {
    return { label: 'All IF', isExposed: true };
  }
  return { label: null, isExposed: false };
}

export function PortsPage() {
  const [ports, setPorts] = useState([]);
  const [search, setSearch] = useState('');
  const [ownedOnly, setOwnedOnly] = useState(false);
  const [protocolFilter, setProtocolFilter] = useState('all'); // all | TCP | UDP
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [probePort, setProbePort] = useState('8765');
  const [probeResult, setProbeResult] = useState(null);
  const [probing, setProbing] = useState(false);
  const [autoSync, setAutoSync] = useState(true);
  const [copiedKey, setCopiedKey] = useState(null);
  const copyTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchListeningPorts({ owned_only: ownedOnly, search: search || undefined });
      setPorts(list || []);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setLoading(false);
    }
  }, [ownedOnly, search]);

  useEffect(() => {
    let active = true;
    fetchListeningPorts({ owned_only: ownedOnly, search: search || undefined })
      .then((list) => {
        if (!active) return;
        setPorts(list || []);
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
      fetchListeningPorts({ owned_only: ownedOnly, search: search || undefined })
        .then((list) => {
          if (active && Array.isArray(list)) setPorts(list);
        })
        .catch(() => { });
    }, 10000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [ownedOnly, search, autoSync]);

  useLiveEvents((msg) => {
    if (msg?.type?.startsWith('server.') || msg?.type?.startsWith('terminal.')) {
      fetchListeningPorts({ owned_only: ownedOnly, search: search || undefined })
        .then((list) => {
          if (Array.isArray(list)) setPorts(list);
        })
        .catch(() => { });
    }
  });

  async function runPortProbe(numeric) {
    if (!numeric || numeric < 1 || numeric > 65535) return;
    setProbing(true);
    setError(null);
    try {
      const diag = await checkPortConflict(numeric);
      setProbeResult({ ...diag, port: numeric });
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setProbing(false);
    }
  }

  function handleCheckPort(e) {
    e.preventDefault();
    runPortProbe(Number(probePort));
  }

  function handleQuickChip(portNum) {
    setProbePort(String(portNum));
    runPortProbe(portNum);
  }

  function handleCopyPort(port, key) {
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(String(port)).catch(() => { });
    }
    setCopiedKey(key);
    if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => setCopiedKey(null), 1400);
  }

  const stats = useMemo(() => {
    let tcp = 0;
    let udp = 0;
    let owned = 0;
    const pidSet = new Set();
    ports.forEach((p) => {
      const proto = String(p.protocol || '').toUpperCase();
      if (proto.startsWith('TCP')) tcp += 1;
      else if (proto.startsWith('UDP')) udp += 1;
      if (p.owned_by_devstation) owned += 1;
      if (p.pid) pidSet.add(p.pid);
    });
    return { total: ports.length, tcp, udp, owned, uniquePids: pidSet.size };
  }, [ports]);

  const visiblePorts = useMemo(() => {
    if (protocolFilter === 'all') return ports;
    return ports.filter((p) =>
      String(p.protocol || '').toUpperCase().startsWith(protocolFilter)
    );
  }, [ports, protocolFilter]);

  const hasFilters = Boolean(search.trim() || ownedOnly || protocolFilter !== 'all');

  function handleResetFilters() {
    setSearch('');
    setOwnedOnly(false);
    setProtocolFilter('all');
  }

  return (
    <div className="ds-pp-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Listening Ports &amp; Conflict Inspector</h1>
          <p className="ds-page-subtitle">
            Inspect active TCP/UDP sockets mapped to running processes and registered DevStation servers.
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

      <div className="ds-pp-stats">
        <div className="ds-pp-stat is-info">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">Active Sockets</span>
            <span className="ds-pp-stat__value">{stats.total}</span>
            <span className="ds-pp-stat__sub">Listening endpoints</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Network size={17} />
          </span>
        </div>

        <div className="ds-pp-stat is-accent">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">DevStation Owned</span>
            <span className="ds-pp-stat__value">{stats.owned}</span>
            <span className="ds-pp-stat__sub">Managed local servers</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <ShieldCheck size={17} />
          </span>
        </div>

        <div className="ds-pp-stat">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">TCP / UDP Split</span>
            <span className="ds-pp-stat__value">
              {stats.tcp} / {stats.udp}
            </span>
            <span className="ds-pp-stat__sub">By transport protocol</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Globe size={17} />
          </span>
        </div>

        <div className="ds-pp-stat">
          <div className="ds-pp-stat__content">
            <span className="ds-pp-stat__label">Bound Processes</span>
            <span className="ds-pp-stat__value">{stats.uniquePids}</span>
            <span className="ds-pp-stat__sub">Distinct PIDs</span>
          </div>
          <span className="ds-pp-stat__icon" aria-hidden="true">
            <Server size={17} />
          </span>
        </div>
      </div>

      <Card
        title="Port Availability & Conflict Diagnostic"
        subtitle="Probe any TCP port (1–65535) to verify whether it is free before starting a local service."
      >
        <div className="ds-pp-probe-layout">
          <form className="ds-pp-probe" onSubmit={handleCheckPort}>
            <span className="ds-pp-probe__prefix" aria-hidden="true">:</span>
            <input
              type="number"
              min={1}
              max={65535}
              className="ds-pp-probe__input"
              value={probePort}
              onChange={(e) => setProbePort(e.target.value)}
              placeholder="5173"
              aria-label="TCP port to check"
            />
            <Button type="submit" variant="primary" size="sm" disabled={probing}>
              <Network size={13} />
              <span>{probing ? 'Checking...' : 'Check Port'}</span>
            </Button>
          </form>

          <div className="ds-pp-probe__chips" aria-label="Quick port presets">
            <span className="ds-pp-probe__chips-label">Quick check:</span>
            {QUICK_PROBE_PORTS.map((portNum) => (
              <button
                key={portNum}
                type="button"
                className={`ds-pp-chip ${Number(probePort) === portNum ? 'is-active' : ''}`}
                onClick={() => handleQuickChip(portNum)}
              >
                :{portNum}
              </button>
            ))}
          </div>
        </div>

        {probeResult && (
          <div
            className={`ds-pp-banner ds-pp-probe-result ${probeResult.available ? 'is-ok' : 'is-warn'}`}
            role="status"
          >
            <span className="ds-pp-banner__main">
              {probeResult.available ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
              <span>{probeResult.message}</span>
            </span>
            <span className="ds-pp-probe-result__badge">
              :{probeResult.port} · {probeResult.available ? 'FREE' : 'IN USE'}
            </span>
          </div>
        )}
      </Card>

      <div className="ds-pp-toolbar">
        <div className="ds-pp-toolbar__row">
          <div className="ds-pp-search-wrap">
            <Search size={14} className="ds-pp-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-pp-search-input"
              placeholder="Filter by port, process name, server, or project..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Filter listening ports"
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
            <div className="ds-pp-segmented" role="group" aria-label="Ownership scope">
              <button
                type="button"
                className={`ds-pp-seg-btn ${!ownedOnly ? 'is-active' : ''}`}
                onClick={() => setOwnedOnly(false)}
                aria-pressed={!ownedOnly}
              >
                All Sockets
              </button>
              <button
                type="button"
                className={`ds-pp-seg-btn ${ownedOnly ? 'is-active' : ''}`}
                onClick={() => setOwnedOnly(true)}
                aria-pressed={ownedOnly}
              >
                DevStation Owned
              </button>
            </div>

            <div className="ds-pp-segmented" role="group" aria-label="Protocol filter">
              {['all', 'TCP', 'UDP'].map((proto) => (
                <button
                  key={proto}
                  type="button"
                  className={`ds-pp-seg-btn ${protocolFilter === proto ? 'is-active' : ''}`}
                  onClick={() => setProtocolFilter(proto)}
                  aria-pressed={protocolFilter === proto}
                >
                  {proto === 'all' ? 'All Proto' : proto}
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
      </div>

      {loading ? (
        <LoadingSkeleton variant="table" count={5} label="Scanning listening TCP/UDP ports..." />
      ) : (
        <Card
          title="Active Listening Sockets"
          subtitle={`Showing ${visiblePorts.length} of ${ports.length} active socket${ports.length === 1 ? '' : 's'}`}
        >
          {visiblePorts.length === 0 ? (
            <div className="ds-pp-empty">
              <span className="ds-pp-empty__icon" aria-hidden="true">
                <Network size={18} />
              </span>
              <p>
                {hasFilters
                  ? 'No listening sockets match your current filters.'
                  : 'No active listening sockets reported.'}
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
                    <th>Port</th>
                    <th>Protocol</th>
                    <th>Bind Address</th>
                    <th>Process</th>
                    <th>PID</th>
                    <th>DevStation Server</th>
                    <th>Project</th>
                  </tr>
                </thead>
                <tbody>
                  {visiblePorts.map((item, idx) => {
                    const rowKey = `${item.protocol}-${item.local_address}-${item.port}-${item.pid}-${idx}`;
                    const bindMeta = getBindMeta(item.local_address);
                    const isCopied = copiedKey === rowKey;
                    return (
                      <tr key={rowKey} className={item.owned_by_devstation ? 'is-owned' : ''}>
                        <td>
                          <div className="ds-pp-port-cell">
                            <span
                              className={`ds-pp-port-pill ${item.owned_by_devstation ? 'is-owned' : ''}`}
                            >
                              :{item.port}
                            </span>
                            <button
                              type="button"
                              className={`ds-pp-copy-btn ${isCopied ? 'is-copied' : ''}`}
                              onClick={() => handleCopyPort(item.port, rowKey)}
                              title={`Copy port ${item.port}`}
                              aria-label={`Copy port ${item.port}`}
                            >
                              {isCopied ? <Check size={12} /> : <Copy size={12} />}
                            </button>
                          </div>
                        </td>
                        <td>
                          <span className={`ds-pp-proto ${getProtocolClass(item.protocol)}`}>
                            {item.protocol}
                          </span>
                        </td>
                        <td>
                          <div className="ds-pp-bind">
                            <code>{item.local_address}</code>
                            {bindMeta.label && (
                              <span
                                className={`ds-pp-bind-tag ${bindMeta.isExposed ? 'is-exposed' : ''}`}
                                title={
                                  bindMeta.isExposed
                                    ? 'Bound on all network interfaces'
                                    : 'Loopback only'
                                }
                              >
                                {bindMeta.isExposed ? <Globe size={9} /> : <Lock size={9} />}
                                {bindMeta.label}
                              </span>
                            )}
                          </div>
                        </td>
                        <td>
                          <div className="ds-pp-name-row">
                            <strong>{item.process_name || 'Unknown'}</strong>
                            {item.owned_by_devstation && (
                              <span className="ds-pp-owned-pill">DevStation</span>
                            )}
                          </div>
                        </td>
                        <td className="ds-pp-num ds-pp-muted">{item.pid || '—'}</td>
                        <td>
                          {item.associated_server_id ? (
                            <Link to={`/servers/${item.associated_server_id}`} className="ds-pp-link">
                              <span>{item.associated_server_name}</span>
                              <ArrowUpRight size={12} aria-hidden="true" />
                            </Link>
                          ) : (
                            <span className="ds-pp-muted">—</span>
                          )}
                        </td>
                        <td>
                          {item.associated_project_name || <span className="ds-pp-muted">—</span>}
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
    </div>
  );
}
