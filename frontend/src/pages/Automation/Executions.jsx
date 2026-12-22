import { AlertTriangle, RotateCw, Square } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { resolveApiBaseUrl } from '../../services/apiClient';
import {
  automationStatusVariant,
  cancelExecution,
  getExecution,
  listExecutions,
  retryExecution,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

export function ExecutionsPage() {
  const { executionId } = useParams();

  const [executions, setExecutions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    listExecutions({ limit: 50 })
      .then((list) => {
        if (!active) return;
        setExecutions(Array.isArray(list) ? list : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load executions.');
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!executionId) return undefined;
    let active = true;
    getExecution(Number(executionId))
      .then((res) => {
        if (active) setSelected(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load execution detail.');
      });
    return () => {
      active = false;
    };
  }, [executionId]);

  useEffect(() => {
    if (!selected || !['Running', 'Queued', 'Waiting for Approval'].includes(selected.status)) {
      return undefined;
    }
    const baseHttp = resolveApiBaseUrl().replace(/\/api\/v1$/, '');
    const wsUrl = baseHttp.replace(/^http/, 'ws') + '/ws/v1/events';
    let socket = null;
    try {
      socket = new WebSocket(wsUrl);
      socket.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.execution_id === selected.id) {
            getExecution(selected.id).then(setSelected).catch(() => {});
          }
        } catch {
          // ignore malformed frames
        }
      };
    } catch {
      // ignore ws init failure
    }
    const timer = window.setInterval(() => {
      getExecution(selected.id).then(setSelected).catch(() => {});
    }, 2000);
    return () => {
      window.clearInterval(timer);
      if (socket) {
        try {
          socket.close();
        } catch {
          // ignore
        }
      }
    };
  }, [selected]);

  const reloadList = async (status = statusFilter) => {
    try {
      const list = await listExecutions({ status: status || undefined, limit: 50 });
      setExecutions(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Filter failed.');
    }
  };

  const handleCancel = async (id) => {
    try {
      const updated = await cancelExecution(id);
      setSelected(updated);
      await reloadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cancel failed.');
    }
  };

  const handleRetry = async (id) => {
    try {
      const next = await retryExecution(id, false);
      setSelected(next);
      await reloadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed.');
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

      {selected && (
        <Card
          title={`Execution #${selected.id}: ${selected.workflow_name || `Workflow #${selected.workflow_id}`}`}
          subtitle={`Trigger: ${selected.trigger_source} • Duration: ${selected.duration !== null ? `${selected.duration}s` : 'Active'}`}
          action={
            <div className="ds-table__actions">
              <Badge variant={automationStatusVariant(selected.status)}>{selected.status}</Badge>
              {['Running', 'Queued', 'Waiting for Approval'].includes(selected.status) && (
                <Button variant="secondary" size="sm" onClick={() => handleCancel(selected.id)}>
                  <Square size={12} />
                  <span>Cancel</span>
                </Button>
              )}
              <Button variant="primary" size="sm" onClick={() => handleRetry(selected.id)}>
                <RotateCw size={12} />
                <span>Retry Workflow</span>
              </Button>
            </div>
          }
        >
          {selected.error_summary && (
            <div className="ds-form__error" style={{ marginBottom: 12 }}>
              {selected.error_summary}
            </div>
          )}

          <div className="ds-auto-steps">
            {(selected.step_executions || []).map((se) => (
              <div key={se.id} className="ds-auto-step">
                <div className="ds-auto-step__head">
                  <div className="ds-auto-step__meta">
                    <span className="ds-auto-step__num">{se.step_order + 1}</span>
                    <strong>{se.step_name}</strong>
                    <span className="mono" style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                      {se.action_type}
                    </span>
                  </div>
                  <div className="ds-table__actions">
                    {se.exit_code !== null && se.exit_code !== undefined && (
                      <span className="mono" style={{ fontSize: '12px' }}>exit {se.exit_code}</span>
                    )}
                    <Badge variant={automationStatusVariant(se.status)}>{se.status}</Badge>
                  </div>
                </div>
                {se.error_message && (
                  <div style={{ fontSize: '12px', color: '#f87171' }}>{se.error_message}</div>
                )}
                {se.output_reference && (
                  <pre className="ds-quality-output" style={{ maxHeight: 200 }}>{se.output_reference}</pre>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card
        title="Workflow Execution History"
        subtitle="Audit log of manual, scheduled, and event-triggered runs."
        action={
          <select
            aria-label="Filter executions by status"
            className="ds-input"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              reloadList(e.target.value);
            }}
          >
            <option value="">All Statuses</option>
            <option value="Completed">Completed</option>
            <option value="Failed">Failed</option>
            <option value="Waiting for Approval">Waiting for Approval</option>
            <option value="Running">Running</option>
            <option value="Cancelled">Cancelled</option>
          </select>
        }
      >
        {executions.length === 0 ? (
          <div className="ds-empty-state">No executions found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Workflow</th>
                  <th>Trigger</th>
                  <th>Status</th>
                  <th>Duration</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {executions.map((ex) => (
                  <tr key={ex.id}>
                    <td>
                      <Link to={`/automation/executions/${ex.id}`} className="ds-link mono" onClick={() => setSelected(ex)}>
                        #{ex.id}
                      </Link>
                    </td>
                    <td>{ex.workflow_name || `Workflow #${ex.workflow_id}`}</td>
                    <td className="mono">{ex.trigger_source}</td>
                    <td><Badge variant={automationStatusVariant(ex.status)}>{ex.status}</Badge></td>
                    <td className="mono">{ex.duration !== null ? `${ex.duration}s` : '—'}</td>
                    <td>
                      <div className="ds-table__actions">
                        <Button variant="secondary" size="sm" onClick={() => setSelected(ex)}>Inspect</Button>
                        <Button variant="secondary" size="sm" onClick={() => handleRetry(ex.id)}>Retry</Button>
                      </div>
                    </td>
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
