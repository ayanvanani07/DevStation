import { AlertTriangle, Check, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  approveRequest,
  automationStatusVariant,
  listApprovals,
  rejectRequest,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

export function ApprovalsPage() {
  const [approvals, setApprovals] = useState([]);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    listApprovals()
      .then((res) => {
        if (active) setApprovals(Array.isArray(res) ? res : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load approvals.');
      });
    return () => {
      active = false;
    };
  }, []);

  const reload = async () => {
    try {
      const res = await listApprovals();
      setApprovals(Array.isArray(res) ? res : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reload failed.');
    }
  };

  const handleDecision = async (approvalId, approve) => {
    setBusyId(approvalId);
    setError(null);
    try {
      if (approve) {
        await approveRequest(approvalId, { async_run: false });
      } else {
        await rejectRequest(approvalId, { note: 'Rejected by user in Approvals UI' });
      }
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval decision failed.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="ds-auto-page">
      <AutomationNav />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Scoped Approval Queue"
        subtitle="Approvals apply strictly to the specific execution step and displayed parameters."
      >
        {approvals.length === 0 ? (
          <div className="ds-empty-state">No workflow approval requests recorded yet.</div>
        ) : (
          <div className="ds-auto-steps">
            {approvals.map((app) => (
              <div key={app.id} className="ds-auto-step">
                <div className="ds-auto-step__head">
                  <div>
                    <strong>{app.action_summary}</strong>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                      <Link to={`/automation/executions/${app.execution_id}`} className="ds-link mono">
                        Execution #{app.execution_id}
                      </Link>{' '}
                      • Action: <span className="mono">{app.action_type}</span>
                    </div>
                  </div>
                  <div className="ds-table__actions">
                    <Badge variant={automationStatusVariant(app.status)}>{app.status}</Badge>
                    {app.status === 'Pending' && (
                      <>
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={busyId === app.id}
                          onClick={() => handleDecision(app.id, true)}
                        >
                          <Check size={12} />
                          <span>Approve</span>
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={busyId === app.id}
                          onClick={() => handleDecision(app.id, false)}
                        >
                          <X size={12} />
                          <span>Reject</span>
                        </Button>
                      </>
                    )}
                  </div>
                </div>
                <pre className="ds-quality-output" style={{ maxHeight: 140 }}>
                  {JSON.stringify(app.action_parameters || {}, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
