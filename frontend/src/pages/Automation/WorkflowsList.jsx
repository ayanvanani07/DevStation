import { AlertTriangle, Copy, Play, Plus, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  automationStatusVariant,
  deleteWorkflow,
  duplicateWorkflow,
  executeWorkflow,
  listWorkflows,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

export function WorkflowsListPage() {
  const navigate = useNavigate();

  const [workflows, setWorkflows] = useState([]);
  const [projects, setProjects] = useState([]);
  const [search, setSearch] = useState('');
  const [projectFilter, setProjectFilter] = useState('');
  const [enabledFilter, setEnabledFilter] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get('/projects'), listWorkflows()])
      .then(([projRes, wfRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        setProjects(Array.isArray(plist) ? plist : []);
        setWorkflows(Array.isArray(wfRes) ? wfRes : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load workflows.');
      });
    return () => {
      active = false;
    };
  }, []);

  const reload = async (q = search, pid = projectFilter, en = enabledFilter) => {
    try {
      const list = await listWorkflows({
        search: q || undefined,
        project_id: pid ? Number(pid) : undefined,
        enabled: en === '' ? undefined : en === 'true',
      });
      setWorkflows(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Filter failed.');
    }
  };

  const handleExecute = async (wfId) => {
    setBusyId(wfId);
    setError(null);
    try {
      const ex = await executeWorkflow(wfId, { trigger_source: 'manual', async_run: false });
      navigate(`/automation/executions/${ex.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Workflow execution failed.');
    } finally {
      setBusyId(null);
    }
  };

  const handleDuplicate = async (wfId) => {
    try {
      await duplicateWorkflow(wfId);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Duplicate failed.');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteWorkflow(deleteTarget.id);
      setDeleteTarget(null);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  return (
    <div className="ds-auto-page">
      <AutomationNav
        rightSlot={
          <Link to="/automation/workflows/new">
            <Button variant="primary" size="sm">
              <Plus size={13} />
              <span>Create Workflow</span>
            </Button>
          </Link>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Automation Workflows"
        subtitle={`${workflows.length} configured workflow${workflows.length === 1 ? '' : 's'}`}
        action={
          <div className="ds-quality-toolbar">
            <input
              type="text"
              className="ds-input"
              placeholder="Search workflows..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                reload(e.target.value, projectFilter, enabledFilter);
              }}
            />
            <select
              aria-label="Filter workflows by project"
              className="ds-input"
              value={projectFilter}
              onChange={(e) => {
                setProjectFilter(e.target.value);
                reload(search, e.target.value, enabledFilter);
              }}
            >
              <option value="">All Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <select
              aria-label="Filter workflows by state"
              className="ds-input"
              value={enabledFilter}
              onChange={(e) => {
                setEnabledFilter(e.target.value);
                reload(search, projectFilter, e.target.value);
              }}
            >
              <option value="">All States</option>
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </select>
          </div>
        }
      >
        {workflows.length === 0 ? (
          <div className="ds-empty-state">No workflows match your filters. Create one or install a starter template.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Project / Workspace</th>
                  <th>Steps</th>
                  <th>State</th>
                  <th>Last Run</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {workflows.map((wf) => (
                  <tr key={wf.id}>
                    <td>
                      <Link to={`/automation/workflows/${wf.id}`} className="ds-link">
                        <strong>{wf.name}</strong>
                      </Link>
                      {wf.description && <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{wf.description}</div>}
                    </td>
                    <td style={{ fontSize: '12px' }}>{wf.project_name || wf.workspace_name || 'Global'}</td>
                    <td className="mono">{(wf.steps || []).length}</td>
                    <td><Badge variant={wf.enabled ? 'success' : 'neutral'}>{wf.enabled ? 'Enabled' : 'Disabled'}</Badge></td>
                    <td>
                      {wf.last_execution_status ? (
                        <Badge variant={automationStatusVariant(wf.last_execution_status)}>
                          {wf.last_execution_status}
                        </Badge>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>Never</span>
                      )}
                    </td>
                    <td>
                      <div className="ds-table__actions">
                        <Button variant="primary" size="sm" disabled={!wf.enabled || busyId === wf.id} onClick={() => handleExecute(wf.id)}>
                          <Play size={12} />
                          <span>{busyId === wf.id ? 'Running...' : 'Execute'}</span>
                        </Button>
                        <Button variant="secondary" size="sm" aria-label={`Duplicate ${wf.name}`} onClick={() => handleDuplicate(wf.id)}>
                          <Copy size={12} />
                        </Button>
                        <Button variant="secondary" size="sm" aria-label={`Delete ${wf.name}`} onClick={() => setDeleteTarget(wf)}>
                          <Trash2 size={12} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Workflow"
        message={`Delete workflow '${deleteTarget?.name || ''}' and its execution history?`}
        confirmLabel="Delete Workflow"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
