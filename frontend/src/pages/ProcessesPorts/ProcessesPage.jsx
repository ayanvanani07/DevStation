import { Cpu, RefreshCw, Square } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import { fetchProcesses, stopOwnedProcess } from '../../services/terminalServerService';
import './ProcessesPorts.css';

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
        .catch(() => {});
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
        .catch(() => {});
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

  return (
    <div className="ds-pp-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Process Manager</h1>
          <p className="ds-page-subtitle">
            Monitor live OS & development processes. Only DevStation-owned processes can be stopped from DevStation.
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
      {notice && <div className="ds-banner ds-banner--info">{notice}</div>}

      <Card>
        <div className="ds-pp-filters">
          <input
            className="ds-input"
            placeholder="Search process name, PID, or project..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select className="ds-input" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="all">All Processes</option>
            <option value="devstation">DevStation Owned Only</option>
            <option value="development">Development Tools</option>
            <option value="node">Node.js</option>
            <option value="python">Python</option>
            <option value="java">Java</option>
            <option value="docker">Docker</option>
            <option value="database">Database</option>
          </select>
          <select className="ds-input" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
            <option value="cpu">Sort by CPU</option>
            <option value="memory">Sort by Memory</option>
            <option value="name">Sort by Name</option>
          </select>
        </div>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="table" count={6} label="Inspecting active OS processes..." />
      ) : (
        <Card title={`Active Processes (${data.total || 0} · ${data.devstation_owned_count || 0} owned by DevStation)`}>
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
                {(data.items || data.processes || []).map((proc) => (
                  <tr key={proc.pid}>
                    <td>
                      <div className="ds-pp-name">
                        <Cpu size={13} /> <strong>{proc.name}</strong>
                      </div>
                      {proc.command_summary && (
                        <code className="ds-pp-cmd">{proc.command_summary}</code>
                      )}
                    </td>
                    <td>{proc.pid}</td>
                    <td>
                      <Badge variant="neutral">{proc.category}</Badge>
                    </td>
                    <td>{proc.cpu_percent?.toFixed?.(1) ?? '0.0'}%</td>
                    <td>{proc.memory_mb?.toFixed?.(1) ?? '0.0'} MB</td>
                    <td>{proc.project_name || '—'}</td>
                    <td>
                      {proc.owned_by_devstation || proc.can_stop ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setConfirmStop(proc)}
                        >
                          <Square size={11} /> Stop Owned
                        </Button>
                      ) : (
                        <Badge variant="neutral">
                          {proc.is_protected || proc.category === 'system' || proc.pid === 0 || proc.pid === 4
                            ? 'System Protected'
                            : 'External (Read-only)'}
                        </Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
