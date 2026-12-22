import { useEffect, useState } from 'react';
import { RefreshCw, Server } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { healthVariant, monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function ServerMonitor() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      const res = await monitoringService.listServers();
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
      .listServers()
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
          <h1>Managed Local Servers</h1>
          <p className="mon-subtitle">
            Centralized view of local development servers registered with DevStation.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="primary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>{loading ? 'Checking...' : 'Refresh'}</span>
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
        <Card
          title="Local Server Registry"
          subtitle={data.message}
          action={
            <Badge variant={data.phase4_implemented ? 'success' : 'default'}>
              {data.phase4_implemented ? `${data.running_count} Running` : 'Phase 4 Planned'}
            </Badge>
          }
        >
          {data.servers.length === 0 ? (
            <div className="mon-notice">
              <Server size={15} style={{ marginRight: 8, verticalAlign: 'middle' }} />
              {data.message}
            </div>
          ) : (
            <div className="mon-table-wrap">
              <table className="mon-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Endpoint</th>
                    <th>PID</th>
                    <th>Status</th>
                    <th>Health Check</th>
                  </tr>
                </thead>
                <tbody>
                  {data.servers.map((srv) => (
                    <tr key={srv.id}>
                      <td>{srv.name}</td>
                      <td className="mon-mono">{srv.url || `${srv.host}:${srv.port || '—'}`}</td>
                      <td className="mon-mono">{srv.pid || '—'}</td>
                      <td>
                        <Badge variant={healthVariant(srv.status)}>{srv.status}</Badge>
                      </td>
                      <td>
                        <Badge variant={healthVariant(srv.health_check_status)}>
                          {srv.health_check_status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
