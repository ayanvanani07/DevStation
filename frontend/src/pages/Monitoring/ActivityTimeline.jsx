import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { healthVariant, monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

const MODULES = [
  { value: 'all', label: 'All Modules' },
  { value: 'monitoring', label: 'Monitoring' },
  { value: 'project', label: 'Projects' },
  { value: 'git', label: 'Git' },
  { value: 'api_workbench', label: 'API Workbench' },
  { value: 'database', label: 'Database' },
  { value: 'hosting', label: 'Hosting & Deploy' },
  { value: 'docker', label: 'Docker' },
  { value: 'quality', label: 'Testing & Quality' },
  { value: 'automation', label: 'Automation' },
  { value: 'system', label: 'System' },
];

export function ActivityTimeline() {
  const [data, setData] = useState(null);
  const [moduleFilter, setModuleFilter] = useState('all');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function refresh(targetPage = page) {
    setLoading(true);
    setError('');
    try {
      const res = await monitoringService.listActivity({
        source_module: moduleFilter,
        severity: severityFilter,
        search: search || undefined,
        page: targetPage,
        page_size: 25,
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
      .listActivity({
        source_module: moduleFilter,
        severity: severityFilter,
        search: search || undefined,
        page,
        page_size: 25,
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
  }, [moduleFilter, severityFilter, search, page]);

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Activity Timeline</h1>
          <p className="mon-subtitle">
            Unified chronological log across DevStation modules with automatic secret and token redaction.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="primary" size="sm" onClick={() => refresh(page)} disabled={loading}>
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

      <Card
        title="Unified Operational Feed"
        subtitle={data ? `${data.total} event(s) matching filters · Page ${data.page}` : 'Loading...'}
      >
        <div className="mon-toolbar" style={{ marginBottom: '0.9rem' }}>
          <input
            type="search"
            className="mon-input"
            placeholder="Search events, projects, messages..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            style={{ minWidth: 240 }}
          />
          <select
            className="mon-select"
            value={moduleFilter}
            onChange={(e) => {
              setPage(1);
              setModuleFilter(e.target.value);
            }}
            aria-label="Filter by module"
          >
            {MODULES.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
          <select
            className="mon-select"
            value={severityFilter}
            onChange={(e) => {
              setPage(1);
              setSeverityFilter(e.target.value);
            }}
            aria-label="Filter by severity"
          >
            <option value="all">All Severities</option>
            <option value="info">Info</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
            <option value="critical">Critical</option>
          </select>
        </div>

        <div className="mon-list">
          {(data?.items || []).map((ev) => (
            <div className="mon-row" key={ev.uid}>
              <div style={{ flex: 1 }}>
                <div className="mon-row-title">{ev.title}</div>
                <div className="mon-row-meta">{ev.message}</div>
                <div className="mon-row-meta mon-mono">
                  {ev.source_module} · {new Date(ev.created_at).toLocaleString()}
                  {ev.project_name ? ` · Project: ${ev.project_name}` : ''}
                </div>
              </div>
              <div className="mon-actions">
                <Badge variant={healthVariant(ev.severity)}>{ev.severity}</Badge>
                <Badge>{ev.status}</Badge>
              </div>
            </div>
          ))}
          {!loading && data?.items?.length === 0 && (
            <div className="mon-notice">No activity matches the selected filters.</div>
          )}
        </div>

        {data && (data.page > 1 || data.has_more) && (
          <div className="mon-toolbar" style={{ marginTop: '0.9rem', justifyContent: 'flex-end' }}>
            <Button
              variant="secondary"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={!data.has_more}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}
