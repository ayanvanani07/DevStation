import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Container, ExternalLink, RefreshCw } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { healthVariant, monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function DockerMonitor() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      const res = await monitoringService.getDockerSummary(true);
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
      .getDockerSummary(true)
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
  }, []);

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Docker Infrastructure Monitor</h1>
          <p className="mon-subtitle">
            Real-time Docker Engine connectivity, context telemetry, and container resource usage via Phase 9.
          </p>
        </div>
        <div className="mon-actions">
          <Link to="/docker" className="mon-subnav-link">
            <ExternalLink size={14} />
            <span>Open Docker Workspace</span>
          </Link>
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

      {data && (
        <>
          <Card
            title="Docker Engine Status"
            subtitle={data.diagnostic_message}
            action={<Badge variant={healthVariant(data.health_status)}>{data.health_status}</Badge>}
          >
            <div className="mon-kpi-grid">
              <div className="mon-kpi-card">
                <span className="mon-kpi-label">Active Context</span>
                <span className="mon-kpi-value">{data.active_context || 'none'}</span>
                <span className="mon-kpi-meta">CLI {data.cli_version || 'unavailable'}</span>
              </div>
              <div className="mon-kpi-card">
                <span className="mon-kpi-label">Running Containers</span>
                <span className="mon-kpi-value">{data.running_count}</span>
                <span className="mon-kpi-meta">{data.stopped_count} stopped · {data.total_count} total</span>
              </div>
              <div className="mon-kpi-card">
                <span className="mon-kpi-label">Compose Projects</span>
                <span className="mon-kpi-value">{data.compose_project_count}</span>
                <span className="mon-kpi-meta">Compose {data.compose_version || 'n/a'}</span>
              </div>
            </div>
          </Card>

          <Card title="Containers" subtitle="Live container stats when Docker Engine is active">
            {!data.daemon_running ? (
              <div className="mon-notice">
                <Container size={15} style={{ marginRight: 8, verticalAlign: 'middle' }} />
                {data.diagnostic_message}
              </div>
            ) : data.containers.length === 0 ? (
              <div className="mon-notice">No containers found on this Docker Engine context.</div>
            ) : (
              <div className="mon-table-wrap">
                <table className="mon-table">
                  <thead>
                    <tr>
                      <th>Container</th>
                      <th>Image</th>
                      <th>State</th>
                      <th>CPU %</th>
                      <th>Memory</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.containers.map((c) => (
                      <tr key={c.id}>
                        <td>
                          <div className="mon-row-title">{c.name}</div>
                          <div className="mon-row-meta mon-mono">{c.short_id}</div>
                        </td>
                        <td className="mon-mono">{c.image}</td>
                        <td>
                          <Badge variant={healthVariant(c.state)}>{c.status || c.state}</Badge>
                        </td>
                        <td className="mon-mono">
                          {c.cpu_percent != null ? `${c.cpu_percent.toFixed(1)}%` : '—'}
                        </td>
                        <td className="mon-mono">
                          {c.memory_usage_text
                            ? `${c.memory_usage_text}${c.memory_percent != null ? ` (${c.memory_percent.toFixed(1)}%)` : ''}`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
