import { Activity, ArrowLeft, Play, RotateCw, Square } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { normalizeApiError } from '../../services/apiClient';
import {
  fetchLocalServer,
  restartLocalServer,
  startLocalServer,
  stopLocalServer,
  triggerServerHealthCheck,
} from '../../services/terminalServerService';
import { ServerLogViewer } from './ServerLogViewer';
import './Servers.css';

export function ServerDetailsPage() {
  const { serverId } = useParams();
  const [server, setServer] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [healthNote, setHealthNote] = useState(null);

  useEffect(() => {
    let active = true;
    fetchLocalServer(serverId)
      .then((data) => {
        if (!active) return;
        setServer(data);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(normalizeApiError(err));
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [serverId]);

  async function runAction(fn) {
    setError(null);
    try {
      const updated = await fn();
      setServer(updated);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleCheckHealth() {
    setError(null);
    try {
      const res = await triggerServerHealthCheck(server.id);
      setHealthNote(res.message);
      const updated = await fetchLocalServer(server.id);
      setServer(updated);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  if (loading) return <LoadingSkeleton variant="cards" count={2} label="Loading server details..." />;
  if (!server) return <Card>{error || 'Server not found.'}</Card>;

  return (
    <div className="ds-servers-page">
      <div className="ds-page-header">
        <div>
          <Link to="/servers" className="ds-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <ArrowLeft size={13} /> Back to Local Servers
          </Link>
          <h1 className="ds-page-title">{server.name}</h1>
          <p className="ds-page-subtitle">
            {server.working_directory} · <code>{server.startup_command}</code>
          </p>
        </div>
        <div className="ds-servers-actions">
          {server.status === 'running' ? (
            <>
              <Button variant="secondary" size="sm" onClick={() => runAction(() => stopLocalServer(server.id))}>
                <Square size={12} /> Stop
              </Button>
              <Button variant="secondary" size="sm" onClick={() => runAction(() => restartLocalServer(server.id))}>
                <RotateCw size={12} /> Restart
              </Button>
            </>
          ) : (
            <Button variant="primary" size="sm" onClick={() => runAction(() => startLocalServer(server.id))}>
              <Play size={12} /> Start
            </Button>
          )}
          <Button variant="secondary" size="sm" onClick={handleCheckHealth}>
            <Activity size={12} /> Run Health Check
          </Button>
        </div>
      </div>

      {error && <div className="ds-banner ds-banner--error">{error}</div>}
      {healthNote && <div className="ds-banner ds-banner--info">{healthNote}</div>}

      <div className="ds-servers-summary">
        <Card>
          <div className="ds-stat-label">Process Status</div>
          <Badge variant={server.status === 'running' ? 'success' : server.status === 'failed' ? 'error' : 'neutral'}>
            {server.status}
          </Badge>
        </Card>
        <Card>
          <div className="ds-stat-label">Health</div>
          <Badge variant={server.health_status === 'healthy' ? 'success' : server.health_status === 'unhealthy' ? 'error' : 'neutral'}>
            {server.health_status}
          </Badge>
        </Card>
        <Card>
          <div className="ds-stat-label">Port / PID</div>
          <div className="ds-stat-value" style={{ fontSize: 18 }}>
            {server.expected_port || 'N/A'} / {server.pid || '—'}
          </div>
        </Card>
        <Card>
          <div className="ds-stat-label">Response Latency</div>
          <div className="ds-stat-value" style={{ fontSize: 18 }}>
            {server.last_response_time_ms != null ? `${server.last_response_time_ms} ms` : '—'}
          </div>
        </Card>
      </div>

      <Card title="Live & Rotating Server Logs">
        <ServerLogViewer serverId={server.id} serverStatus={server.status} />
      </Card>
    </div>
  );
}
