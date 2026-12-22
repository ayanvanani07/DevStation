import { AlertTriangle, ArrowDown, ArrowUp, Eye, Play, Plus, Save, ShieldCheck, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  createWorkflow,
  dryRunWorkflow,
  executeWorkflow,
  getWorkflow,
  listAutomationActions,
  listAutomationEvents,
  updateWorkflow,
  validateWorkflow,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

function createBlankStep(order = 0) {
  return {
    name: `Step ${order + 1}`,
    action_type: 'env.check_tools',
    configurationText: '{}',
    timeout_seconds: 120,
    max_retries: 0,
    continue_on_failure: false,
    requires_approval: false,
    enabled: true,
  };
}

export function WorkflowBuilderPage() {
  const { workflowId } = useParams();
  const navigate = useNavigate();
  const isNew = !workflowId || workflowId === 'new';

  const [projects, setProjects] = useState([]);
  const [workspaces, setWorkspaces] = useState([]);
  const [actions, setActions] = useState([]);
  const [events, setEvents] = useState([]);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [projectId, setProjectId] = useState('');
  const [workspaceId, setWorkspaceId] = useState('');
  const [enabled, setEnabled] = useState(true);
  const [steps, setSteps] = useState([createBlankStep(0)]);
  const [variables, setVariables] = useState([]);
  const [triggers, setTriggers] = useState([{ trigger_type: 'manual', configuration: {}, enabled: true }]);

  const [validationResult, setValidationResult] = useState(null);
  const [dryRunResult, setDryRunResult] = useState(null);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiClient.get('/projects'),
      apiClient.get('/workspaces'),
      listAutomationActions(),
      listAutomationEvents(),
    ])
      .then(([projRes, wsRes, actRes, evRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        const wlist = wsRes.data?.workspaces || wsRes.data || [];
        setProjects(Array.isArray(plist) ? plist : []);
        setWorkspaces(Array.isArray(wlist) ? wlist : []);
        setActions(Array.isArray(actRes) ? actRes : []);
        setEvents(Array.isArray(evRes) ? evRes : []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (isNew) return undefined;
    let active = true;
    getWorkflow(Number(workflowId))
      .then((wf) => {
        if (!active) return;
        setName(wf.name);
        setDescription(wf.description || '');
        setProjectId(wf.project_id ? String(wf.project_id) : '');
        setWorkspaceId(wf.workspace_id ? String(wf.workspace_id) : '');
        setEnabled(Boolean(wf.enabled));
        setSteps(
          (wf.steps || []).map((s) => ({
            name: s.name,
            action_type: s.action_type,
            configurationText: JSON.stringify(s.configuration || {}, null, 2),
            timeout_seconds: s.timeout_seconds ?? 120,
            max_retries: s.retry_configuration?.max_retries ?? 0,
            continue_on_failure: Boolean(s.continue_on_failure),
            requires_approval: Boolean(s.requires_approval),
            enabled: Boolean(s.enabled),
          }))
        );
        setVariables(
          (wf.variables || []).map((v) => ({
            key: v.key,
            value_type: v.value_type,
            value: v.is_sensitive ? '' : v.value || '',
            is_sensitive: Boolean(v.is_sensitive),
          }))
        );
        setTriggers(
          (wf.triggers || []).map((t) => ({
            trigger_type: t.trigger_type,
            configuration: t.configuration || {},
            enabled: Boolean(t.enabled),
          }))
        );
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load workflow.');
      });
    return () => {
      active = false;
    };
  }, [isNew, workflowId]);

  const buildPayload = () => {
    const parsedSteps = steps.map((st, idx) => {
      let cfg;
      try {
        cfg = st.configurationText.trim() ? JSON.parse(st.configurationText) : {};
      } catch (err) {
        throw new Error(`Invalid JSON configuration in step '${st.name}': ${err.message}`, { cause: err });
      }
      return {
        name: st.name.trim() || `Step ${idx + 1}`,
        action_type: st.action_type,
        configuration: cfg,
        step_order: idx,
        timeout_seconds: Number(st.timeout_seconds) || 120,
        retry_configuration: Number(st.max_retries) > 0 ? { max_retries: Number(st.max_retries) } : {},
        continue_on_failure: Boolean(st.continue_on_failure),
        requires_approval: Boolean(st.requires_approval),
        enabled: Boolean(st.enabled),
      };
    });

    return {
      name: name.trim(),
      description: description.trim() || null,
      project_id: projectId ? Number(projectId) : null,
      workspace_id: workspaceId ? Number(workspaceId) : null,
      enabled,
      steps: parsedSteps,
      variables: variables
        .filter((v) => v.key.trim())
        .map((v) => ({
          key: v.key.trim(),
          value_type: v.value_type,
          value: v.value,
          is_sensitive: Boolean(v.is_sensitive),
        })),
      triggers,
    };
  };

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const payload = buildPayload();
      if (isNew) {
        const created = await createWorkflow(payload);
        setNotice(`Created workflow '${created.name}'.`);
        navigate(`/automation/workflows/${created.id}`);
        return created;
      }
      const updated = await updateWorkflow(Number(workflowId), payload);
      setNotice(`Saved changes to '${updated.name}'.`);
      return updated;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Save failed.');
      return null;
    } finally {
      setSaving(false);
    }
  };

  const handleValidate = async () => {
    const wf = await handleSave();
    if (!wf) return;
    try {
      const res = await validateWorkflow(wf.id);
      setValidationResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validation failed.');
    }
  };

  const handleDryRun = async () => {
    const wf = await handleSave();
    if (!wf) return;
    try {
      const res = await dryRunWorkflow(wf.id);
      setDryRunResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dry run failed.');
    }
  };

  const handleExecute = async () => {
    const wf = await handleSave();
    if (!wf) return;
    setRunning(true);
    setError(null);
    try {
      const ex = await executeWorkflow(wf.id, { trigger_source: 'manual', async_run: false });
      navigate(`/automation/executions/${ex.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const moveStep = (idx, dir) => {
    const target = idx + dir;
    if (target < 0 || target >= steps.length) return;
    setSteps((prev) => {
      const next = [...prev];
      const [item] = next.splice(idx, 1);
      next.splice(target, 0, item);
      return next;
    });
  };

  return (
    <div className="ds-auto-page">
      <AutomationNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={handleValidate} disabled={saving}>
              <ShieldCheck size={13} />
              <span>Validate</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleDryRun} disabled={saving}>
              <Eye size={13} />
              <span>Dry Run</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleSave} disabled={saving}>
              <Save size={13} />
              <span>{saving ? 'Saving...' : 'Save'}</span>
            </Button>
            <Button variant="primary" size="sm" onClick={handleExecute} disabled={saving || running}>
              <Play size={13} />
              <span>{running ? 'Running...' : 'Execute'}</span>
            </Button>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="ds-empty-state" style={{ textAlign: 'left', padding: '8px 12px' }}>
          {notice}
        </div>
      )}

      {validationResult && (
        <Card
          title="Workflow Validation Result"
          action={<Badge variant={validationResult.valid ? 'success' : 'danger'}>{validationResult.valid ? 'Valid' : 'Invalid'}</Badge>}
        >
          {validationResult.valid ? (
            <div>All step action types, variable references, triggers, and retry rules are valid.</div>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {validationResult.errors.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          )}
        </Card>
      )}

      {dryRunResult && (
        <Card
          title="Dry-Run Preview (Zero Side Effects Executed)"
          subtitle={`Integrations: ${(dryRunResult.required_integrations || []).join(', ') || 'None'} • Approval gates: ${dryRunResult.approval_gates_count}`}
          action={<Badge variant={dryRunResult.valid ? 'success' : 'danger'}>{dryRunResult.valid ? 'Ready' : 'Blocked'}</Badge>}
        >
          <pre className="ds-quality-output">{JSON.stringify(dryRunResult.steps, null, 2)}</pre>
        </Card>
      )}

      <Card title={isNew ? 'Create Workflow' : 'Workflow Builder'} subtitle="Assemble approved DevStation actions into a sequential pipeline.">
        <div className="ds-quality-grid-2">
          <input
            type="text"
            aria-label="Workflow name"
            className="ds-input"
            placeholder="Workflow Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <input
            type="text"
            aria-label="Workflow description"
            className="ds-input"
            placeholder="Description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <select aria-label="Associated project" className="ds-input" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
            <option value="">No project (Global)</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <select aria-label="Associated workspace" className="ds-input" value={workspaceId} onChange={(e) => setWorkspaceId(e.target.value)}>
            <option value="">No workspace</option>
            {workspaces.map((w) => (
              <option key={w.id} value={w.id}>{w.name}</option>
            ))}
          </select>
        </div>
        <label className="ds-checkbox" style={{ marginTop: 10 }}>
          <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
          <span>Workflow Enabled</span>
        </label>
      </Card>

      <Card
        title="Ordered Workflow Steps"
        subtitle="Only registered DevStation action types execute; steps run sequentially."
        action={
          <Button variant="secondary" size="sm" onClick={() => setSteps((prev) => [...prev, createBlankStep(prev.length)])}>
            <Plus size={12} />
            <span>Add Step</span>
          </Button>
        }
      >
        <div className="ds-auto-steps">
          {steps.map((st, idx) => (
            <div key={idx} className={`ds-auto-step ${!st.enabled ? 'is-disabled' : ''}`}>
              <div className="ds-auto-step__head">
                <div className="ds-auto-step__meta">
                  <span className="ds-auto-step__num">{idx + 1}</span>
                  <input
                    type="text"
                    aria-label={`Step ${idx + 1} name`}
                    className="ds-input"
                    value={st.name}
                    onChange={(e) =>
                      setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)))
                    }
                  />
                  <select
                    aria-label={`Step ${idx + 1} action`}
                    className="ds-input"
                    value={st.action_type}
                    onChange={(e) =>
                      setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, action_type: e.target.value } : x)))
                    }
                  >
                    {actions.length === 0 ? (
                      <option value={st.action_type}>{st.action_type}</option>
                    ) : (
                      actions.map((a) => (
                        <option key={a.action_type} value={a.action_type}>
                          {a.category}: {a.display_name} ({a.action_type})
                        </option>
                      ))
                    )}
                  </select>
                </div>

                <div className="ds-table__actions">
                  <Button variant="secondary" size="sm" onClick={() => moveStep(idx, -1)} disabled={idx === 0}><ArrowUp size={12} /></Button>
                  <Button variant="secondary" size="sm" onClick={() => moveStep(idx, 1)} disabled={idx === steps.length - 1}><ArrowDown size={12} /></Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                    disabled={steps.length <= 1}
                  >
                    <Trash2 size={12} />
                  </Button>
                </div>
              </div>

              <textarea
                aria-label={`Step ${idx + 1} configuration`}
                className="ds-auto-json"
                value={st.configurationText}
                onChange={(e) =>
                  setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, configurationText: e.target.value } : x)))
                }
              />

              <div className="ds-quality-toolbar">
                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={st.enabled}
                    onChange={(e) =>
                      setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, enabled: e.target.checked } : x)))
                    }
                  />
                  <span>Enabled</span>
                </label>
                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={st.requires_approval}
                    onChange={(e) =>
                      setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, requires_approval: e.target.checked } : x)))
                    }
                  />
                  <span>Require Approval</span>
                </label>
                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={st.continue_on_failure}
                    onChange={(e) =>
                      setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, continue_on_failure: e.target.checked } : x)))
                    }
                  />
                  <span>Continue on Failure</span>
                </label>
                <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Retries:</span>
                <input
                  type="number"
                  min={0}
                  max={3}
                  className="ds-input mono"
                  style={{ width: 70 }}
                  value={st.max_retries}
                  onChange={(e) =>
                    setSteps((prev) => prev.map((x, i) => (i === idx ? { ...x, max_retries: Number(e.target.value) } : x)))
                  }
                />
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="ds-quality-grid-2">
        <Card
          title="Workflow Variables"
          subtitle="Use {{vars.key}}, {{project.path}}, or {{steps.step_name.stdout}}."
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setVariables((prev) => [...prev, { key: '', value_type: 'text', value: '', is_sensitive: false }])}
            >
              <Plus size={12} />
              <span>Add Variable</span>
            </Button>
          }
        >
          {variables.length === 0 ? (
            <div className="ds-empty-state">No workflow variables defined.</div>
          ) : (
            <div className="ds-form">
              {variables.map((v, idx) => (
                <div key={idx} className="ds-quality-toolbar">
                  <input
                    type="text"
                    className="ds-input mono"
                    placeholder="key"
                    value={v.key}
                    onChange={(e) => setVariables((prev) => prev.map((x, i) => (i === idx ? { ...x, key: e.target.value } : x)))}
                  />
                  <input
                    type={v.is_sensitive ? 'password' : 'text'}
                    className="ds-input mono"
                    placeholder="value"
                    value={v.value}
                    onChange={(e) => setVariables((prev) => prev.map((x, i) => (i === idx ? { ...x, value: e.target.value } : x)))}
                  />
                  <label className="ds-checkbox">
                    <input
                      type="checkbox"
                      checked={v.is_sensitive}
                      onChange={(e) => setVariables((prev) => prev.map((x, i) => (i === idx ? { ...x, is_sensitive: e.target.checked } : x)))}
                    />
                    <span>Secret</span>
                  </label>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Triggers"
          subtitle="Manual, scheduled (cron/interval/once), or internal event subscriptions."
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setTriggers((prev) => [...prev, { trigger_type: 'cron', configuration: { cron: '0 * * * *' }, enabled: false }])}
            >
              <Plus size={12} />
              <span>Add Trigger</span>
            </Button>
          }
        >
          <div className="ds-form">
            {triggers.map((tr, idx) => (
              <div key={idx} className="ds-quality-toolbar">
                <select
                  className="ds-input"
                  value={tr.trigger_type}
                  onChange={(e) => {
                    const tt = e.target.value;
                    const defCfg =
                      tt === 'cron'
                        ? { cron: '*/30 * * * *' }
                        : tt === 'interval'
                          ? { interval_seconds: 300 }
                          : tt === 'event'
                            ? { event_name: events[0]?.event_name || 'quality.run_completed' }
                            : {};
                    setTriggers((prev) => prev.map((x, i) => (i === idx ? { ...x, trigger_type: tt, configuration: defCfg } : x)));
                  }}
                >
                  <option value="manual">Manual</option>
                  <option value="interval">Interval</option>
                  <option value="cron">Cron (5-field)</option>
                  <option value="once">One-Time</option>
                  <option value="event">DevStation Event</option>
                </select>
                {tr.trigger_type === 'cron' && (
                  <input
                    type="text"
                    className="ds-input mono"
                    value={tr.configuration?.cron || ''}
                    onChange={(e) =>
                      setTriggers((prev) => prev.map((x, i) => (i === idx ? { ...x, configuration: { cron: e.target.value } } : x)))
                    }
                  />
                )}
                {tr.trigger_type === 'interval' && (
                  <input
                    type="number"
                    min={10}
                    className="ds-input mono"
                    value={tr.configuration?.interval_seconds || 300}
                    onChange={(e) =>
                      setTriggers((prev) => prev.map((x, i) => (i === idx ? { ...x, configuration: { interval_seconds: Number(e.target.value) } } : x)))
                    }
                  />
                )}
                {tr.trigger_type === 'event' && (
                  <select
                    className="ds-input"
                    value={tr.configuration?.event_name || ''}
                    onChange={(e) =>
                      setTriggers((prev) => prev.map((x, i) => (i === idx ? { ...x, configuration: { event_name: e.target.value } } : x)))
                    }
                  >
                    {events.map((ev) => (
                      <option key={ev.event_name} value={ev.event_name}>{ev.event_name}</option>
                    ))}
                  </select>
                )}
                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={tr.enabled}
                    onChange={(e) =>
                      setTriggers((prev) => prev.map((x, i) => (i === idx ? { ...x, enabled: e.target.checked } : x)))
                    }
                  />
                  <span>Enabled</span>
                </label>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
