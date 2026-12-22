import { useEffect, useState } from 'react';
import { BellRing, Check, CheckCheck, RefreshCw, X } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { healthVariant, monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function AlertsPage() {
  const [data, setData] = useState(null);
  const [includeResolved, setIncludeResolved] = useState(false);
  const [severityFilter, setSeverityFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      const res = await monitoringService.listAlerts({
        include_resolved: includeResolved,
        include_dismissed: includeResolved,
        severity: severityFilter,
      });
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleEvaluateNow() {
    setLoading(true);
    setError('');
    setNotice('');
    try {
      await monitoringService.evaluateAlerts();
      await refresh();
      setNotice('Alert rules evaluated against live system and Docker metrics.');
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  }

  async function handleMarkRead(id) {
    setError('');
    try {
      const res = await monitoringService.markAlertRead(id, true);
      setNotice(res.message);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDismiss(id) {
    setError('');
    try {
      const res = await monitoringService.dismissAlert(id);
      setNotice(res.message);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleResolve(id) {
    setError('');
    setNotice('');
    try {
      const res = await monitoringService.resolveAlert(id);
      setNotice(res.message);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    let active = true;
    monitoringService
      .listAlerts({
        include_resolved: includeResolved,
        include_dismissed: includeResolved,
        severity: severityFilter,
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
  }, [includeResolved, severityFilter]);

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Alerts & Notifications</h1>
          <p className="mon-subtitle">
            Deduplicated threshold and operational warnings. Alerts can only be resolved after live verification passes.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="secondary" size="sm" onClick={handleEvaluateNow} disabled={loading}>
            <BellRing size={14} />
            <span>Evaluate Rules Now</span>
          </Button>
          <Button variant="primary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>Refresh</span>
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
        title="Alert Tray"
        subtitle={
          data
            ? `${data.active_count} active · ${data.unread_count} unread · Showing ${data.total}`
            : 'Loading...'
        }
      >
        <div className="mon-toolbar" style={{ marginBottom: '0.9rem' }}>
          <select
            className="mon-select"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            aria-label="Severity filter"
          >
            <option value="all">All Severities</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
            <option value="critical">Critical</option>
          </select>
          <label className="mon-checkbox-row">
            <input
              type="checkbox"
              checked={includeResolved}
              onChange={(e) => setIncludeResolved(e.target.checked)}
            />
            <span>Include resolved & dismissed</span>
          </label>
        </div>

        <div className="mon-list">
          {(data?.items || []).map((al) => (
            <div className="mon-row" key={al.id}>
              <div style={{ flex: 1 }}>
                <div className="mon-row-title">
                  {al.title} {!al.is_read && <Badge variant="warning">Unread</Badge>}
                </div>
                <div className="mon-row-meta">{al.message}</div>
                <div className="mon-row-meta mon-mono">
                  {al.source_module} · Seen {al.occurrence_count}x · Last{' '}
                  {new Date(al.last_seen_at).toLocaleString()}
                </div>
              </div>
              <div className="mon-actions">
                <Badge variant={healthVariant(al.severity)}>{al.severity}</Badge>
                {al.is_resolved ? (
                  <Badge variant="success">Resolved</Badge>
                ) : (
                  <>
                    {!al.is_read && (
                      <Button variant="secondary" size="sm" onClick={() => handleMarkRead(al.id)}>
                        <Check size={13} />
                        <span>Mark Read</span>
                      </Button>
                    )}
                    <Button variant="secondary" size="sm" onClick={() => handleDismiss(al.id)}>
                      <X size={13} />
                      <span>Dismiss</span>
                    </Button>
                    <Button variant="primary" size="sm" onClick={() => handleResolve(al.id)}>
                      <CheckCheck size={13} />
                      <span>Verify & Resolve</span>
                    </Button>
                  </>
                )}
              </div>
            </div>
          ))}
          {!loading && data?.items?.length === 0 && (
            <div className="mon-notice">No active alerts match your filter.</div>
          )}
        </div>
      </Card>
    </div>
  );
}
