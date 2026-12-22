import { AlertTriangle, Plus, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  automationStatusVariant,
  getAutomationDashboard,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

export function AutomationDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = () => {
    setLoading(true);
    getAutomationDashboard()
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load automation dashboard.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let active = true;
    getAutomationDashboard()
      .then((res) => {
        if (!active) return;
        setData(res);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load automation dashboard.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const executions = data?.recent_executions || [];
  const approvals = data?.pending_approvals || [];
  const schedules = data?.upcoming_schedules || [];

  return (
    <div className="ds-auto-page">
      <AutomationNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={load} disabled={loading}>
              <RefreshCw size={13} />
              <span>Refresh</span>
            </Button>
            <Link to="/automation/workflows/new">
              <Button variant="primary" size="sm">
                <Plus size={13} />
                <span>New Workflow</span>
              </Button>
            </Link>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {data && (
        <div className="ds-quality-stats">
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Total Workflows</span>
            <span className="ds-quality-stat__value">{data.total_workflows}</span>
          </div>
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Enabled Workflows</span>
            <span className="ds-quality-stat__value">{data.enabled_workflows}</span>
          </div>
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Running</span>
            <span className="ds-quality-stat__value">{data.running_executions}</span>
          </div>
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Failed Runs</span>
            <span className="ds-quality-stat__value">{data.failed_executions}</span>
          </div>
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Pending Approvals</span>
            <span className="ds-quality-stat__value">{data.pending_approvals_count}</span>
          </div>
          <div className="ds-quality-stat">
            <span className="ds-quality-stat__label">Agent Scheduler</span>
            <div>
              <Badge variant={data.scheduler_running ? 'success' : 'neutral'}>
                {data.scheduler_running ? 'Active' : 'Stopped'}
              </Badge>
            </div>
          </div>
        </div>
      )}

      <div className="ds-quality-grid-2">
        <Card
          title="Recent Executions"
          subtitle="Live and historical workflow runs."
          action={<Link to="/automation/executions"><Button variant="secondary" size="sm">View All</Button></Link>}
        >
          {executions.length === 0 ? (
            <div className="ds-empty-state">No workflow executions recorded yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Run</th>
                    <th>Workflow</th>
                    <th>Trigger</th>
                    <th>Status</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {executions.slice(0, 8).map((ex) => (
                    <tr key={ex.id}>
                      <td><Link to={`/automation/executions/${ex.id}`} className="ds-link mono">#{ex.id}</Link></td>
                      <td>{ex.workflow_name || `Workflow #${ex.workflow_id}`}</td>
                      <td className="mono" style={{ fontSize: '12px' }}>{ex.trigger_source}</td>
                      <td><Badge variant={automationStatusVariant(ex.status)}>{ex.status}</Badge></td>
                      <td className="mono">{ex.duration !== null ? `${ex.duration}s` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card
          title="Pending Approval Gates"
          subtitle="Sensitive steps waiting for explicit user authorization."
          action={<Link to="/automation/approvals"><Button variant="secondary" size="sm">Manage</Button></Link>}
        >
          {approvals.length === 0 ? (
            <div className="ds-empty-state">No pending approval requests.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Workflow Action</th>
                    <th>Status</th>
                    <th>Open</th>
                  </tr>
                </thead>
                <tbody>
                  {approvals.map((app) => (
                    <tr key={app.id}>
                      <td>{app.action_summary}</td>
                      <td><Badge variant="warning">{app.status}</Badge></td>
                      <td><Link to="/automation/approvals"><Button variant="primary" size="sm">Review</Button></Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Card title="Upcoming Scheduled Executions" subtitle="Managed locally by DevStation Agent with skip-missed-runs protection.">
        {schedules.length === 0 ? (
          <div className="ds-empty-state">No active scheduled triggers configured.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Workflow</th>
                  <th>Type</th>
                  <th>Next Run</th>
                  <th>Last Triggered</th>
                </tr>
              </thead>
              <tbody>
                {schedules.map((tr) => (
                  <tr key={tr.id}>
                    <td><Link to={`/automation/workflows/${tr.workflow_id}`} className="ds-link">{tr.workflow_name}</Link></td>
                    <td className="mono">{tr.trigger_type}</td>
                    <td className="mono" style={{ fontSize: '12px' }}>{tr.next_run_at ? new Date(tr.next_run_at).toLocaleString() : '—'}</td>
                    <td className="mono" style={{ fontSize: '12px' }}>{tr.last_triggered_at ? new Date(tr.last_triggered_at).toLocaleString() : 'Never'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
