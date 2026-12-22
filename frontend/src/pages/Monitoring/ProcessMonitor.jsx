import { useEffect, useState } from 'react';
import { RefreshCw, ShieldAlert, Square } from 'lucide-react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

const CATEGORIES = [
  { value: 'all', label: 'All Processes' },
  { value: 'development', label: 'Development Tools' },
  { value: 'devstation', label: 'Owned by DevStation' },
  { value: 'node', label: 'Node.js' },
  { value: 'python', label: 'Python' },
  { value: 'java', label: 'Java' },
  { value: 'docker', label: 'Docker' },
  { value: 'database', label: 'Database' },
];

export function ProcessMonitor() {
  const [data, setData] = useState(null);
  const [category, setCategory] = useState('development');
  const [sortBy, setSortBy] = useState('cpu');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [stopTarget, setStopTarget] = useState(null);
  const [stopping, setStopping] = useState(false);

  async function refresh(nextCategory = category, nextSort = sortBy, nextSearch = search) {
    setLoading(true);
    setError('');
    try {
      const res = await monitoringService.listProcesses({
        category: nextCategory,
        sort_by: nextSort,
        search: nextSearch || undefined,
        limit: 100,
      });
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    monitoringService
      .listProcesses({
        category,
        sort_by: sortBy,
        search: search || undefined,
        limit: 100,
      })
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
    return () => {
      active = false;
    };
  }, [category, sortBy, search]);

  async function handleConfirmStop() {
    if (!stopTarget) return;
    setStopping(true);
    setError('');
    setNotice('');
    try {
      const res = await monitoringService.stopProcess(stopTarget.pid, {
        confirm: true,
        reason: 'Stopped from DevStation Process Monitor',
      });
      setNotice(res.message);
      setStopTarget(null);
      await refresh();
    } catch (err) {
      setError(err.message);
      setStopTarget(null);
    } finally {
      setStopping(false);
    }
  }

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Process Monitor</h1>
          <p className="mon-subtitle">
            Inspect active processes cleanly. Only processes directly owned by DevStation can be stopped.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="primary" size="sm" onClick={() => refresh()} disabled={loading}>
            <RefreshCw size={14} />
            <span>{loading ? 'Loading...' : 'Refresh'}</span>
          </Button>
        </div>
      </div>

      <MonitoringNav />

      {error && (
        <div className="mon-error" role="alert">
          {error}
        </div>
      )}
      {notice && <div className="mon-notice">{notice}</div>}

      <Card
        title="Process Filters & Safety Scope"
        subtitle={
          data
            ? `${data.total} matched · ${data.devstation_owned_count} DevStation-owned · ${data.development_count} dev runtime(s)`
            : 'Loading...'
        }
      >
        <div className="mon-toolbar" style={{ marginBottom: '0.9rem' }}>
          <input
            type="search"
            className="mon-input"
            placeholder="Search name, PID, project, command..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ minWidth: 240 }}
          />
          <select
            className="mon-select"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            aria-label="Process category"
          >
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <select
            className="mon-select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort processes"
          >
            <option value="cpu">Sort: CPU %</option>
            <option value="memory">Sort: Memory MB</option>
            <option value="name">Sort: Name</option>
          </select>
        </div>

        <div className="mon-table-wrap">
          <table className="mon-table">
            <thead>
              <tr>
                <th>PID</th>
                <th>Name</th>
                <th>Category</th>
                <th>CPU %</th>
                <th>Memory</th>
                <th>Ownership / Project</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items || []).map((proc) => (
                <tr key={proc.pid}>
                  <td className="mon-mono">{proc.pid}</td>
                  <td>
                    <div className="mon-row-title">{proc.name}</div>
                    {proc.command_summary && (
                      <div className="mon-row-meta mon-mono">{proc.command_summary}</div>
                    )}
                  </td>
                  <td>
                    <Badge>{proc.category}</Badge>
                  </td>
                  <td className="mon-mono">{proc.cpu_percent.toFixed(1)}%</td>
                  <td className="mon-mono">{proc.memory_mb.toFixed(1)} MB</td>
                  <td>
                    {proc.owned_by_devstation ? (
                      <Badge variant="success">{proc.ownership_reason || 'DevStation Owned'}</Badge>
                    ) : proc.is_protected ? (
                      <Badge variant="warning">
                        <ShieldAlert size={11} style={{ marginRight: 4 }} /> Protected OS
                      </Badge>
                    ) : (
                      <span className="mon-row-meta">{proc.project_name || 'External process'}</span>
                    )}
                  </td>
                  <td>
                    {proc.can_stop ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setStopTarget(proc)}
                      >
                        <Square size={12} />
                        <span>Stop</span>
                      </Button>
                    ) : (
                      <span className="mon-row-meta">Read-only</span>
                    )}
                  </td>
                </tr>
              ))}
              {!loading && data?.items?.length === 0 && (
                <tr>
                  <td colSpan={7} className="mon-row-meta">
                    No processes match the current filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <ConfirmDialog
        open={Boolean(stopTarget)}
        title="Stop DevStation-Managed Process"
        message={
          stopTarget
            ? `Terminate '${stopTarget.name}' (PID ${stopTarget.pid})?`
            : ''
        }
        detail={
          stopTarget
            ? `Ownership: ${stopTarget.ownership_reason || 'DevStation subprocess'}. Only managed DevStation child tasks are permitted to stop.`
            : ''
        }
        confirmLabel="Stop Process"
        busy={stopping}
        onConfirm={handleConfirmStop}
        onCancel={() => setStopTarget(null)}
      />
    </div>
  );
}
