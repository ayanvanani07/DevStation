import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Edit3,
  ListChecks,
  Play,
  Plus,
  Radio,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Square,
  Workflow,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import {
  approveAIAction,
  cancelAITask,
  createAITask,
  executeAITask,
  exportAITaskToWorkflow,
  fetchAIApprovals,
  fetchAITasks,
  fetchContextSources,
  normalizeApiError,
  rejectAIAction,
  retryAITask,
  streamAITaskExecution,
  updateAITaskStep,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import { DiffPreview } from './components/DiffPreview';
import { MarkdownMessage } from './MarkdownMessage';
import './Assistant.css';

const PIPELINE_STAGES = ['understand', 'plan', 'execute', 'verify', 'report'];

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

function getStageStatus(task, stageName) {
  const currentIdx = PIPELINE_STAGES.indexOf((task.lifecycle_stage || '').toLowerCase());
  const stageIdx = PIPELINE_STAGES.indexOf(stageName);
  if (task.status === 'completed') return 'is-done';
  if (stageIdx < currentIdx) return 'is-done';
  if (stageIdx === currentIdx) return 'is-current';
  return '';
}

export function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [approvals, setApprovals] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [busyApprovalId, setBusyApprovalId] = useState(null);
  const [editingStep, setEditingStep] = useState(null);
  const [statusFilter, setStatusFilter] = useState('all');
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [exportedWorkflow, setExportedWorkflow] = useState(null);
  const streamAbortRef = useRef(null);

  const [form, setForm] = useState({
    user_request: '',
    execution_mode: 'assist',
    explanation_level: 'intermediate',
    project_id: '',
    max_steps: 6,
  });

  const refreshAll = useCallback(async () => {
    const [taskList, appList, ctx] = await Promise.all([
      fetchAITasks(),
      fetchAIApprovals('pending'),
      fetchContextSources().catch(() => ({ projects: [] })),
    ]);
    setTasks(taskList || []);
    setApprovals(appList || []);
    setProjects(ctx?.projects || []);
    if (taskList?.length && !selectedTaskId) {
      setSelectedTaskId(taskList[0].id);
    }
  }, [selectedTaskId]);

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
        if (t?.length) setSelectedTaskId(t[0].id);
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
      if (streamAbortRef.current) streamAbortRef.current.abort();
    };
  }, []);

  useLiveEvents(
    useCallback((evt) => {
      const tp = String(evt?.type || '');
      if (tp.startsWith('ai.task.') || tp.startsWith('ai.approval.')) {
        Promise.all([fetchAITasks().catch(() => null), fetchAIApprovals('pending').catch(() => null)])
          .then(([tList, aList]) => {
            if (tList) setTasks(tList);
            if (aList) setApprovals(aList);
          });
      }
    }, [])
  );

  const stats = useMemo(() => {
    const completed = tasks.filter((t) => t.status === 'completed').length;
    const activeCount = tasks.filter((t) =>
      ['planned', 'running', 'awaiting_approval'].includes(t.status)
    ).length;
    const failed = tasks.filter((t) => t.status === 'failed').length;
    return { total: tasks.length, completed, activeCount, failed };
  }, [tasks]);

  const filteredTasks = useMemo(() => {
    if (statusFilter === 'all') return tasks;
    return tasks.filter((t) => t.status === statusFilter);
  }, [tasks, statusFilter]);

  const selectedTask = useMemo(() => {
    return tasks.find((t) => t.id === selectedTaskId) || filteredTasks[0] || null;
  }, [tasks, filteredTasks, selectedTaskId]);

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
      setSelectedTaskId(created.id);
      setForm((p) => ({ ...p, user_request: '' }));
      setNotice(
        `Planned task #${created.id} (${created.steps.length} step(s)). Edit steps or click Execute Plan.`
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
      setNotice(`Task #${updated.id} status: ${updated.status} (stage=${updated.lifecycle_stage}).`);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  async function handleStreamExecute(taskId) {
    setBusyId(`stream:${taskId}`);
    setError(null);
    setNotice(null);
    const ctrl = new AbortController();
    streamAbortRef.current = ctrl;
    try {
      await streamAITaskExecution(taskId, {
        signal: ctrl.signal,
        onEvent: (evt) => {
          if (evt.type === 'step_update' && evt.step) {
            setTasks((prev) =>
              prev.map((t) =>
                t.id === taskId
                  ? {
                      ...t,
                      steps: t.steps.map((s) => (s.id === evt.step.id ? evt.step : s)),
                    }
                  : t
              )
            );
          } else if (evt.type === 'approval_required' && evt.task) {
            setTasks((prev) => prev.map((t) => (t.id === evt.task.id ? evt.task : t)));
            if (evt.approval) setApprovals((prev) => [evt.approval, ...prev]);
          } else if (evt.type === 'done' && evt.task) {
            setTasks((prev) => prev.map((t) => (t.id === evt.task.id ? evt.task : t)));
            setNotice(`Streamed execution finished: ${evt.task.status}`);
          } else if (evt.type === 'error') {
            setError(evt.message || 'Task streaming failed');
          }
        },
      });
    } catch (err) {
      if (err?.name !== 'AbortError') setError(normalizeApiError(err));
    } finally {
      setBusyId(null);
      streamAbortRef.current = null;
    }
  }

  async function handleSaveStepEdit(e) {
    e.preventDefault();
    if (!editingStep || !selectedTask) return;
    setError(null);
    setBusyId(`step:${editingStep.id}`);
    try {
      const parsedArgs = editingStep.argsText.trim() ? JSON.parse(editingStep.argsText) : {};
      const updated = await updateAITaskStep(selectedTask.id, editingStep.id, {
        title: editingStep.title.trim(),
        arguments_json: parsedArgs,
        skipped_by_user: editingStep.skipped_by_user,
      });
      setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setEditingStep(null);
      setNotice('Task step updated cleanly before execution.');
    } catch (err) {
      setError(err?.message || normalizeApiError(err));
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
            Structured 10-stage agent orchestration with editable plans, live step streaming, and
            one-click Automation export.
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

      <AssistantNav pendingApprovalsCount={approvals.length} />

      {!loading && (
        <div className="ds-ai-stats">
          <div className="ds-ai-stat is-info">
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Total Tasks</span>
              <ListChecks size={15} className="ds-ai-stat__icon" aria-hidden="true" />
            </div>
            <span className="ds-ai-stat__value">{stats.total}</span>
            <span className="ds-ai-stat__sub">Recorded agent runs</span>
          </div>
          <div className={`ds-ai-stat ${stats.activeCount > 0 ? 'is-warn' : ''}`}>
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Active / Queued</span>
              <Play size={15} className="ds-ai-stat__icon" aria-hidden="true" />
            </div>
            <span className="ds-ai-stat__value">{stats.activeCount}</span>
            <span className="ds-ai-stat__sub">Planned, running, or waiting</span>
          </div>
          <div className={`ds-ai-stat ${approvals.length > 0 ? 'is-warn' : ''}`}>
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Approval Gates</span>
              <ShieldAlert size={15} className="ds-ai-stat__icon" aria-hidden="true" />
            </div>
            <span className="ds-ai-stat__value">{approvals.length}</span>
            <span className="ds-ai-stat__sub">Pending user review</span>
          </div>
          <div className="ds-ai-stat is-ok">
            <div className="ds-ai-stat__top">
              <span className="ds-ai-stat__label">Completed</span>
              <CheckCircle2 size={15} className="ds-ai-stat__icon" aria-hidden="true" />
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
          <button type="button" className="ds-ai-banner__close" onClick={() => setError(null)} aria-label="Dismiss error">
            <X size={14} />
          </button>
        </div>
      )}

      {notice && (
        <div className="ds-ai-banner is-info" role="status">
          <span className="ds-ai-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
            {exportedWorkflow && (
              <Link to="/automation" className="ds-ai-banner__link">
                Open Workflows ({exportedWorkflow.name})
              </Link>
            )}
          </span>
          <button type="button" className="ds-ai-banner__close" onClick={() => setNotice(null)} aria-label="Dismiss notice">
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
                {app.diff_preview && (
                  <DiffPreview
                    diffText={app.diff_preview}
                    title={app.arguments_json?.relative_path || 'Proposed Diff'}
                    compact
                  />
                )}
                <div className="ds-ai-btn-row">
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={busyApprovalId === app.id}
                    onClick={async () => {
                      setError(null);
                      setNotice(null);
                      setBusyApprovalId(app.id);
                      try {
                        await approveAIAction(app.id);
                        setNotice(`Approved action '${app.title}'.`);
                        await refreshAll();
                      } catch (err) {
                        setError(normalizeApiError(err));
                      } finally {
                        setBusyApprovalId(null);
                      }
                    }}
                  >
                    <Check size={12} />
                    <span>{busyApprovalId === app.id ? 'Approving...' : 'Approve Action'}</span>
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busyApprovalId === app.id}
                    onClick={async () => {
                      setError(null);
                      setNotice(null);
                      setBusyApprovalId(app.id);
                      try {
                        await rejectAIAction(app.id);
                        setNotice(`Rejected action '${app.title}'.`);
                        await refreshAll();
                      } catch (err) {
                        setError(normalizeApiError(err));
                      } finally {
                        setBusyApprovalId(null);
                      }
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
            <label className="ds-field">
              <span>Max Steps (1–12)</span>
              <input
                type="number"
                min={1}
                max={12}
                className="ds-input mono"
                value={form.max_steps}
                onChange={(e) => setForm((p) => ({ ...p, max_steps: e.target.value }))}
              />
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
        <div className="ds-ai-task-workbench">
          <div className="ds-ai-form-stack">
            <div className="ds-ai-btn-row">
              {['all', 'planned', 'completed', 'failed'].map((st) => (
                <button
                  key={st}
                  type="button"
                  className={`ds-ai-subtab ${statusFilter === st ? 'is-active' : ''}`}
                  onClick={() => setStatusFilter(st)}
                >
                  {st}
                </button>
              ))}
            </div>
            <div className="ds-ai-task-list">
              {filteredTasks.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  className={`ds-ai-task-row ${selectedTask?.id === t.id ? 'is-active' : ''}`}
                  onClick={() => setSelectedTaskId(t.id)}
                >
                  <div className="ds-ai-msg__head">
                    <strong>#{t.id} · {t.title}</strong>
                    <Badge variant={getStatusVariant(t.status)}>{t.status}</Badge>
                  </div>
                  <span className="ds-muted-text mono">
                    {t.execution_mode} · {t.steps?.length || 0} step(s)
                  </span>
                </button>
              ))}
            </div>
          </div>

          {selectedTask && (
            <Card
              title={`#${selectedTask.id} · ${selectedTask.title}`}
              subtitle={`Mode: ${selectedTask.execution_mode} · Stage: ${selectedTask.lifecycle_stage} · Category: ${selectedTask.task_category}`}
              action={<Badge variant={getStatusVariant(selectedTask.status)}>{selectedTask.status}</Badge>}
            >
              <div className="ds-ai-pipeline" aria-label="Task lifecycle stages">
                {PIPELINE_STAGES.map((st) => (
                  <div key={st} className={`ds-ai-pipeline__stage ${getStageStatus(selectedTask, st)}`}>
                    {st}
                  </div>
                ))}
              </div>

              <div className="ds-ai-step-list">
                {selectedTask.steps.map((st) => (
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
                            <span className="ds-ai-chip mono">
                              {st.tool_id} · L{st.risk_level}
                            </span>
                          )}
                          {st.user_edited && <span className="ds-ai-chip is-info">Edited</span>}
                        </span>
                        <div className="ds-ai-btn-row">
                          {['planned', 'awaiting_approval', 'failed'].includes(selectedTask.status) && (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() =>
                                setEditingStep({
                                  id: st.id,
                                  title: st.title,
                                  argsText: JSON.stringify(st.arguments_json || {}, null, 2),
                                  skipped_by_user: Boolean(st.skipped_by_user),
                                })
                              }
                              title="Edit step parameters"
                            >
                              <Edit3 size={12} />
                            </Button>
                          )}
                          <Badge variant={getStatusVariant(st.status)}>{st.status}</Badge>
                        </div>
                      </div>
                      {st.error_message && <div className="ds-ai-banner is-error">{st.error_message}</div>}
                      {st.result_json && (
                        <pre className="ds-ai-approval-diff is-compact">
                          {JSON.stringify(st.result_json, null, 2)}
                        </pre>
                      )}
                    </div>
                  </div>
                ))}

                {selectedTask.final_report && (
                  <div className="ds-ai-task-report">
                    <MarkdownMessage content={selectedTask.final_report} />
                  </div>
                )}

                <div className="ds-ai-task-actions">
                  {['planned', 'awaiting_approval'].includes(selectedTask.status) && (
                    <>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => handleExecute(selectedTask.id)}
                        disabled={busyId === selectedTask.id || busyId === `stream:${selectedTask.id}`}
                      >
                        <Play size={12} />
                        <span>
                          {busyId === selectedTask.id
                            ? 'Executing...'
                            : selectedTask.status === 'awaiting_approval'
                              ? 'Resume Task'
                              : 'Execute Plan'}
                        </span>
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleStreamExecute(selectedTask.id)}
                        disabled={busyId === selectedTask.id || busyId === `stream:${selectedTask.id}`}
                      >
                        <Radio size={12} />
                        <span>{busyId === `stream:${selectedTask.id}` ? 'Streaming...' : 'Stream Live'}</span>
                      </Button>
                    </>
                  )}

                  {['failed', 'canceled'].includes(selectedTask.status) && (
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={busyId === selectedTask.id}
                      onClick={async () => {
                        setError(null);
                        setBusyId(selectedTask.id);
                        try {
                          const retried = await retryAITask(selectedTask.id);
                          setTasks((prev) => prev.map((t) => (t.id === retried.id ? retried : t)));
                          setNotice(`Retried task #${retried.id}: ${retried.status}`);
                        } catch (err) {
                          setError(normalizeApiError(err));
                        } finally {
                          setBusyId(null);
                        }
                      }}
                    >
                      <RotateCcw size={12} />
                      <span>Retry from Failed</span>
                    </Button>
                  )}

                  {['planned', 'running', 'awaiting_approval'].includes(selectedTask.status) && (
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={busyId === selectedTask.id}
                      onClick={async () => {
                        setError(null);
                        setBusyId(selectedTask.id);
                        try {
                          const upd = await cancelAITask(selectedTask.id);
                          setTasks((prev) => prev.map((t) => (t.id === upd.id ? upd : t)));
                        } catch (err) {
                          setError(normalizeApiError(err));
                        } finally {
                          setBusyId(null);
                        }
                      }}
                    >
                      <Square size={12} />
                      <span>Cancel Task</span>
                    </Button>
                  )}

                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busyId === `export:${selectedTask.id}`}
                    onClick={async () => {
                      setError(null);
                      setBusyId(`export:${selectedTask.id}`);
                      try {
                        const res = await exportAITaskToWorkflow(selectedTask.id);
                        setExportedWorkflow(res);
                        setNotice(`Exported to Automation Workflow '${res.name}'.`);
                      } catch (err) {
                        setError(normalizeApiError(err));
                      } finally {
                        setBusyId(null);
                      }
                    }}
                  >
                    <Workflow size={12} />
                    <span>Export to Workflow</span>
                  </Button>
                </div>
              </div>
            </Card>
          )}
        </div>
      )}

      <Modal
        open={Boolean(editingStep)}
        title="Edit Task Step Before Execution"
        onClose={() => setEditingStep(null)}
        maxWidth={500}
      >
        {editingStep && (
          <form className="ds-ai-form-stack" onSubmit={handleSaveStepEdit}>
            <label className="ds-field">
              <span>Step Title</span>
              <input
                className="ds-input"
                value={editingStep.title}
                onChange={(e) => setEditingStep((p) => ({ ...p, title: e.target.value }))}
                required
              />
            </label>
            <label className="ds-field">
              <span>Arguments JSON</span>
              <textarea
                className="ds-input mono"
                rows={4}
                value={editingStep.argsText}
                onChange={(e) => setEditingStep((p) => ({ ...p, argsText: e.target.value }))}
              />
            </label>
            <label className={`ds-ai-toggle-compact ${editingStep.skipped_by_user ? 'is-active' : ''}`}>
              <input
                type="checkbox"
                checked={editingStep.skipped_by_user}
                onChange={(e) =>
                  setEditingStep((p) => ({ ...p, skipped_by_user: e.target.checked }))
                }
              />
              <span>Skip this step during execution</span>
            </label>
            <div className="ds-ai-btn-row">
              <Button type="button" variant="secondary" size="sm" onClick={() => setEditingStep(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={busyId === `step:${editingStep.id}`}>
                Save Step Changes
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
