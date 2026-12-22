import { AlertTriangle, CheckCircle2, Network, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import { checkPortConflict, fetchListeningPorts } from '../../services/terminalServerService';
import './ProcessesPorts.css';

export function PortsPage() {
  const [ports, setPorts] = useState([]);
  const [search, setSearch] = useState('');
  const [ownedOnly, setOwnedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [probePort, setProbePort] = useState('8765');
  const [probeResult, setProbeResult] = useState(null);
  const [autoSync, setAutoSync] = useState(true);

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
        .catch(() => {});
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
        .catch(() => {});
    }
  });

  async function handleCheckPort(e) {
    e.preventDefault();
    const numeric = Number(probePort);
    if (!numeric || numeric < 1 || numeric > 65535) return;
    setError(null);
    try {
      const diag = await checkPortConflict(numeric);
      setProbeResult(diag);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  return (
    <div className="ds-pp-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Listening Ports & Conflict Inspector</h1>
          <p className="ds-page-subtitle">
            Inspect active TCP/UDP sockets mapped to running processes and registered DevStation servers.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <Button
            variant={autoSync ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setAutoSync((prev) => !prev)}
          >
            {autoSync ? 'Live Sync: ON' : 'Live Sync: OFF'}
          </Button>
          <Button variant="secondary" size="sm" onClick={load} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'ds-spin' : ''} /> Refresh
          </Button>
        </div>
      </div>

      {error && <div className="ds-banner ds-banner--error">{error}</div>}

      <Card title="Port Availability & Conflict Diagnostic">
        <form className="ds-pp-probe" onSubmit={handleCheckPort}>
          <input
            type="number"
            min={1}
            max={65535}
            className="ds-input"
            value={probePort}
            onChange={(e) => setProbePort(e.target.value)}
            placeholder="Check TCP port (e.g. 5173)"
          />
          <Button type="submit" variant="primary" size="sm">
            <Network size={14} /> Check Port
          </Button>
        </form>
        {probeResult && (
          <div className={`ds-banner ${probeResult.available ? 'ds-banner--info' : 'ds-banner--warn'}`} style={{ marginTop: 10 }}>
            {probeResult.available ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
            <span>{probeResult.message}</span>
          </div>
        )}
      </Card>

      <Card>
        <div className="ds-pp-filters">
          <input
            className="ds-input"
            placeholder="Filter by port, process name, server, or project..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <label className="ds-checkbox">
            <input
              type="checkbox"
              checked={ownedOnly}
              onChange={(e) => setOwnedOnly(e.target.checked)}
            />
            <span>DevStation Owned Only</span>
          </label>
        </div>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="table" count={5} label="Scanning listening TCP/UDP ports..." />
      ) : (
        <Card title={`Active Listening Sockets (${ports.length})`}>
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
                {ports.map((item, idx) => (
                  <tr key={`${item.protocol}-${item.local_address}-${item.port}-${item.pid}-${idx}`}>
                    <td><strong>:{item.port}</strong></td>
                    <td><Badge variant="neutral">{item.protocol}</Badge></td>
                    <td><code>{item.local_address}</code></td>
                    <td>
                      {item.process_name || 'Unknown'}{' '}
                      {item.owned_by_devstation && <Badge variant="success">DevStation</Badge>}
                    </td>
                    <td>{item.pid || '—'}</td>
                    <td>
                      {item.associated_server_id ? (
                        <Link to={`/servers/${item.associated_server_id}`}>
                          {item.associated_server_name}
                        </Link>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>{item.associated_project_name || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
