import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ListChecks,
  Play,
  Plus,
  RefreshCw,
  ShieldAlert,
  Square,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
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

function getStepCircleClass(status) {
  if (status === 'completed') return 'is-completed';
  if (status === 'failed') return 'is-failed';
  if (status === 'awaiting_approval') return 'is-awaiting';
  return '';
}

function getStatusVariant(status) {
  if (status === 'completed') return 'success';
  if (status === 'failed') return 'error';
  if (status === 'awaiting_approval') return 'warning';
  return 'neutral';
}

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

  const stats = useMemo(() => {
    const completed = tasks.filter((t) => t.status === 'completed').length;
    const activeCount = tasks.filter((t) =>
      ['planned', 'running', 'awaiting_approval'].includes(t.status)
    ).length;
    const failed = tasks.filter((t) => t.status === 'failed').length;
    return { total: tasks.length, completed, activeCount, failed };
  }, [tasks]);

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
      setNotice(
        `Planned task #${created.id} (${created.steps.length} step(s)). Review and click Execute.`
      );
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
      setNotice(
        `Task #${updated.id} status: ${updated.status} (stage=${updated.lifecycle_stage}).`
      );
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
            Structured 10-stage agent orchestration (Understand → Plan → Gate Approvals → Execute
            → Verify → Report).
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => refreshAll().catch((e) => setError(normalizeApiError(e)))}
        >
          <RefreshCw size={13} />
          <span>Refresh</span>
        </Button>
      </div>

      <AssistantNav />

      {!loading && (
        <div className="ds-ai-stats">
          <div className="ds-ai-stat is-info">
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Total Tasks</span>
              <span className="ds-ai-stat__icon" aria-hidden="true">
                <ListChecks size={15} />
              </span>
            </div>
            <span className="ds-ai-stat__value">{stats.total}</span>
            <span className="ds-ai-stat__sub">Recorded agent runs</span>
          </div>
          <div className={`ds-ai-stat ${stats.activeCount > 0 ? 'is-warn' : ''}`}>
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Active / Queued</span>
              <span className="ds-ai-stat__icon" aria-hidden="true">
                <Play size={15} />
              </span>
            </div>
            <span className="ds-ai-stat__value">{stats.activeCount}</span>
            <span className="ds-ai-stat__sub">Planned, running, or waiting</span>
          </div>
          <div className={`ds-ai-stat ${approvals.length > 0 ? 'is-warn' : ''}`}>
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Approval Gates</span>
              <span className="ds-ai-stat__icon" aria-hidden="true">
                <ShieldAlert size={15} />
              </span>
            </div>
            <span className="ds-ai-stat__value">{approvals.length}</span>
            <span className="ds-ai-stat__sub">Pending user review</span>
          </div>
          <div className="ds-ai-stat is-ok">
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Completed</span>
              <span className="ds-ai-stat__icon" aria-hidden="true">
                <CheckCircle2 size={15} />
              </span>
            </div>
            <span className="ds-ai-stat__value">{stats.completed}</span>
            <span className="ds-ai-stat__sub">{stats.failed} failed</span>
          </div>
        </div>
      )}

      {error && (
        <div className="ds-ai-banner is-error" role="alert">
          <span className="ds-ai-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
          <button
            type="button"
            className="ds-ai-banner__close"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {notice && (
        <div className="ds-ai-banner is-info" role="status">
          <span className="ds-ai-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-ai-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {approvals.length > 0 && (
        <Card title={`Pending Approval Gates (${approvals.length})`}>
          <div className="ds-ai-approval-stack">
            {approvals.map((app) => (
              <div key={app.id} className="ds-ai-approval-card">
                <div className="ds-ai-msg__head">
                  <span className="ds-ai-msg__meta">
                    <ShieldAlert size={14} aria-hidden="true" />
                    <strong>{app.title}</strong>
                  </span>
                  <span className="ds-ai-chip is-warn">{app.action_type}</span>
                </div>
                <p className="ds-muted-text">{app.summary}</p>
                <div className="ds-ai-btn-row">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={async () => {
                      await approveAIAction(app.id);
                      await refreshAll();
                    }}
                  >
                    <Check size={12} />
                    <span>Approve Action</span>
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={async () => {
                      await rejectAIAction(app.id);
                      await refreshAll();
                    }}
                  >
                    <X size={12} />
                    <span>Reject</span>
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card title="TaskPlanner — Create Autonomous Task">
        <form className="ds-ai-form-stack" onSubmit={handlePlan}>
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
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="ds-ai-btn-row">
            <Button type="submit" variant="primary" size="sm" disabled={busyId === 'plan'}>
              <Plus size={14} />
              <span>{busyId === 'plan' ? 'Planning...' : 'Plan Task'}</span>
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading autonomous task executions..." />
      ) : tasks.length === 0 ? (
        <div className="ds-ai-empty">
          <span className="ds-ai-empty__icon" aria-hidden="true">
            <ListChecks size={20} />
          </span>
          <p>No autonomous AI tasks planned yet. Describe a developer goal above to start.</p>
        </div>
      ) : (
        tasks.map((task) => (
          <Card
            key={task.id}
            title={`#${task.id} · ${task.title}`}
            subtitle={`Mode: ${task.execution_mode} · Stage: ${task.lifecycle_stage} · Category: ${task.task_category}`}
            action={<Badge variant={getStatusVariant(task.status)}>{task.status}</Badge>}
          >
            <div className="ds-ai-step-list">
              {task.steps.map((st) => (
                <div key={st.id} className="ds-ai-step">
                  <div className="ds-ai-step__rail" aria-hidden="true">
                    <span className={`ds-ai-step__num ${getStepCircleClass(st.status)}`}>
                      {st.step_index}
                    </span>
                    <span className="ds-ai-step__line" />
                  </div>
                  <div className="ds-ai-step__body">
                    <div className="ds-ai-msg__head">
                      <span className="ds-ai-msg__meta">
                        <strong>{st.title}</strong>
                        {st.tool_id && (
                          <span className="ds-ai-chip">
                            {st.tool_id} · L{st.risk_level}
                          </span>
                        )}
                      </span>
                      <Badge variant={getStatusVariant(st.status)}>{st.status}</Badge>
                    </div>
                    {st.error_message && (
                      <div className="ds-ai-banner is-error">{st.error_message}</div>
                    )}
                    {st.result_json && (
                      <pre className="ds-ai-approval-diff is-compact">
                        {JSON.stringify(st.result_json, null, 2)}
                      </pre>
                    )}
                  </div>
                </div>
              ))}

              {task.final_report && (
                <pre className="ds-ai-approval-diff">{task.final_report}</pre>
              )}

              <div className="ds-ai-task-actions">
                {['planned', 'awaiting_approval'].includes(task.status) && (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => handleExecute(task.id)}
                    disabled={busyId === task.id}
                  >
                    <Play size={12} />
                    <span>
                      {busyId === task.id
                        ? 'Executing...'
                        : task.status === 'awaiting_approval'
                          ? 'Resume Task'
                          : 'Execute Plan'}
                    </span>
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
                    <Square size={12} />
                    <span>Cancel Task</span>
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
