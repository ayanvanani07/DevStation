import { Check, Play, Plus, RefreshCw, Square, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  approveAIAction,
  cancelAITask,
  createAITask,
  executeAITask,
  fetchAIApprovals,
  fetchAITasks,
  fetchContextSources,
  normalizeApiError,
  rejectAIAction,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [form, setForm] = useState({
    user_request: '',
    execution_mode: 'assist',
    explanation_level: 'intermediate',
    project_id: '',
    max_steps: 6,
  });

  async function refreshAll() {
    const [taskList, appList, ctx] = await Promise.all([
      fetchAITasks(),
      fetchAIApprovals('pending'),
      fetchContextSources().catch(() => ({ projects: [] })),
    ]);
    setTasks(taskList || []);
    setApprovals(appList || []);
    setProjects(ctx?.projects || []);
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAITasks(),
      fetchAIApprovals('pending'),
      fetchContextSources().catch(() => ({ projects: [] })),
    ])
      .then(([t, a, c]) => {
        if (!active) return;
        setTasks(t || []);
        setApprovals(a || []);
        setProjects(c?.projects || []);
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
  }, []);

  async function handlePlan(e) {
    e.preventDefault();
    if (!form.user_request.trim()) return;
    setError(null);
    setNotice(null);
    setBusyId('plan');
    try {
      const created = await createAITask({
        user_request: form.user_request.trim(),
        execution_mode: form.execution_mode,
        explanation_level: form.explanation_level,
        project_id: form.project_id ? Number(form.project_id) : null,
        max_steps: Number(form.max_steps),
      });
      setTasks((prev) => [created, ...prev]);
      setForm((p) => ({ ...p, user_request: '' }));
      setNotice(`Planned task #${created.id} (${created.steps.length} step(s)). Review and click Execute.`);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  async function handleExecute(taskId) {
    setBusyId(taskId);
    setError(null);
    setNotice(null);
    try {
      const updated = await executeAITask(taskId);
      setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setApprovals((await fetchAIApprovals('pending')) || []);
      setNotice(`Task #${updated.id} status: ${updated.status} (stage=${updated.lifecycle_stage}).`);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Universal AI Autonomous Tasks</h1>
          <p className="ds-page-subtitle">
            Structured 10-stage agent orchestration (Understand &rarr; Plan &rarr; Gate Approvals &rarr; Execute &rarr; Verify &rarr; Report).
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => refreshAll().catch((e) => setError(normalizeApiError(e)))}>
          <RefreshCw size={13} /> Refresh
        </Button>
      </div>

      <AssistantNav />

      {error && <div className="ds-banner ds-banner--error" role="alert">{error}</div>}
      {notice && <div className="ds-banner ds-banner--info" role="status">{notice}</div>}

      {approvals.length > 0 && (
        <Card title={`Pending Approval Gates (${approvals.length})`}>
          {approvals.map((app) => (
            <div key={app.id} className="ds-ai-msg" style={{ marginBottom: 8 }}>
              <div className="ds-ai-msg__head">
                <strong>{app.title}</strong>
                <Badge variant="warning">{app.action_type}</Badge>
              </div>
              <p className="ds-muted-text">{app.summary}</p>
              <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={async () => {
                    await approveAIAction(app.id);
                    await refreshAll();
                  }}
                >
                  <Check size={12} /> Approve Action
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={async () => {
                    await rejectAIAction(app.id);
                    await refreshAll();
                  }}
                >
                  <X size={12} /> Reject
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}

      <Card title="TaskPlanner — Create Autonomous Task">
        <form className="ds-server-form" onSubmit={handlePlan}>
          <label className="ds-field">
            <span>Goal / Developer Task</span>
            <textarea
              className="ds-input"
              rows={2}
              value={form.user_request}
              onChange={(e) => setForm((p) => ({ ...p, user_request: e.target.value }))}
              placeholder="e.g. Inspect my local servers and active ports, or review project Git status and recent tests..."
              required
            />
          </label>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Execution Mode</span>
              <select
                className="ds-input"
                value={form.execution_mode}
                onChange={(e) => setForm((p) => ({ ...p, execution_mode: e.target.value }))}
              >
                <option value="ask">Ask (Plan/answer only, no actions)</option>
                <option value="observe">Observe (Read-only inspection)</option>
                <option value="assist">Assist (Propose actions &amp; require approval)</option>
                <option value="agent">Agent (Run low-risk steps; gate Level 2/3)</option>
              </select>
            </label>
            <label className="ds-field">
              <span>Explanation Level</span>
              <select
                className="ds-input"
                value={form.explanation_level}
                onChange={(e) => setForm((p) => ({ ...p, explanation_level: e.target.value }))}
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </label>
            <label className="ds-field">
              <span>Project Scope</span>
              <select
                className="ds-input"
                value={form.project_id}
                onChange={(e) => setForm((p) => ({ ...p, project_id: e.target.value }))}
              >
                <option value="">All Workspace</option>
                {projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>{p.name}</option>
                ))}
              </select>
            </label>
          </div>
          <div>
            <Button type="submit" variant="primary" size="sm" disabled={busyId === 'plan'}>
              <Plus size={14} /> {busyId === 'plan' ? 'Planning...' : 'Plan Task'}
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading autonomous task executions..." />
      ) : tasks.length === 0 ? (
        <Card className="ds-empty-box">No autonomous AI tasks planned yet.</Card>
      ) : (
        tasks.map((task) => (
          <Card
            key={task.id}
            title={`#${task.id} · ${task.title}`}
            subtitle={`Mode: ${task.execution_mode} · Stage: ${task.lifecycle_stage} · Category: ${task.task_category}`}
            action={
              <Badge variant={task.status === 'completed' ? 'success' : task.status === 'failed' ? 'error' : task.status === 'awaiting_approval' ? 'warning' : 'neutral'}>
                {task.status}
              </Badge>
            }
          >
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {task.steps.map((st) => (
                <div key={st.id} className="ds-ai-msg">
                  <div className="ds-ai-msg__head">
                    <span>
                      <strong>Step {st.step_index}: {st.title}</strong>
                      {st.tool_id && <span className="mono"> · {st.tool_id} (L{st.risk_level})</span>}
                    </span>
                    <Badge variant={st.status === 'completed' ? 'success' : st.status === 'failed' ? 'error' : st.status === 'awaiting_approval' ? 'warning' : 'neutral'}>
                      {st.status}
                    </Badge>
                  </div>
                  {st.error_message && <div className="ds-banner ds-banner--error">{st.error_message}</div>}
                  {st.result_json && (
                    <pre className="ds-ai-approval-diff" style={{ maxHeight: 140 }}>
                      {JSON.stringify(st.result_json, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
              {task.final_report && (
                <pre className="ds-ai-approval-diff">{task.final_report}</pre>
              )}
              <div style={{ display: 'flex', gap: 8 }}>
                {['planned', 'awaiting_approval'].includes(task.status) && (
                  <Button variant="primary" size="sm" onClick={() => handleExecute(task.id)} disabled={busyId === task.id}>
                    <Play size={12} /> {busyId === task.id ? 'Executing...' : task.status === 'awaiting_approval' ? 'Resume Task' : 'Execute Plan'}
                  </Button>
                )}
                {['planned', 'running', 'awaiting_approval'].includes(task.status) && (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={async () => {
                      const upd = await cancelAITask(task.id);
                      setTasks((prev) => prev.map((t) => (t.id === upd.id ? upd : t)));
                    }}
                  >
                    <Square size={12} /> Cancel Task
                  </Button>
                )}
              </div>
            </div>
          </Card>
        ))
      )}
    </div>
  );
}
