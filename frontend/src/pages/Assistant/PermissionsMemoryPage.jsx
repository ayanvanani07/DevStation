import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Eye,
  FileCode2,
  Pencil,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldOff,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  approveProposedMemory,
  createAIMemory,
  deleteAIMemory,
  fetchAIMemories,
  fetchAIToolExecutions,
  fetchAIToolPermissions,
  fetchContextSources,
  normalizeApiError,
  readProjectRulesFile,
  rejectProposedMemory,
  revokeAllToolAutoApprove,
  syncMemoryToRulesFile,
  updateAIMemory,
  updateAIToolPermission,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

function getRiskChipClass(level) {
  if (level >= 3) return 'is-err';
  if (level === 2) return 'is-warn';
  if (level === 1) return 'is-info';
  return 'is-ok';
}

export function PermissionsMemoryPage() {
  const [permissions, setPermissions] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [memories, setMemories] = useState([]);
  const [projects, setProjects] = useState([]);
  const [selectedProjectScope, setSelectedProjectScope] = useState('');
  const [permCategoryFilter, setPermCategoryFilter] = useState('all');
  const [permSearch, setPermSearch] = useState('');

  const [rulesTargetProject, setRulesTargetProject] = useState('');
  const [rulesFileType, setRulesFileType] = useState('.devstation-rules');
  const [rulesPreview, setRulesPreview] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [editTarget, setEditTarget] = useState(null);
  const [auditDetail, setAuditDetail] = useState(null);
  const [busyMemoryId, setBusyMemoryId] = useState(null);
  const [revokeConfirm, setRevokeConfirm] = useState(false);

  const [memForm, setMemForm] = useState({
    memory_type: 'preference',
    project_id: '',
    title: '',
    content: '',
  });

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAIToolPermissions(),
      fetchAIToolExecutions(50),
      fetchAIMemories(),
      Promise.resolve(fetchContextSources?.()).catch(() => ({ projects: [] })),
    ])
      .then(([p, ex, mem, ctx]) => {
        if (!active) return;
        setPermissions(p || []);
        setExecutions(ex || []);
        setMemories(mem || []);
        const projList = ctx?.projects || [];
        setProjects(projList);
        if (projList.length > 0) setRulesTargetProject(String(projList[0].id));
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

  async function handleScopeChange(nextProjId) {
    setSelectedProjectScope(nextProjId);
    setError(null);
    try {
      const scoped = await fetchAIToolPermissions(nextProjId ? Number(nextProjId) : null);
      setPermissions(scoped || []);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleAddMemory(e) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (memForm.memory_type === 'project' && projects.length > 0 && !memForm.project_id) {
      setError('Select a registered project for Project Convention memory.');
      return;
    }
    try {
      const created = await createAIMemory({
        memory_type: memForm.memory_type,
        project_id:
          memForm.memory_type === 'project' && memForm.project_id
            ? Number(memForm.project_id)
            : null,
        title: memForm.title.trim(),
        content: memForm.content.trim(),
        enabled: true,
        user_approved: true,
      });
      setMemories((prev) => [created, ...prev]);
      setMemForm({ memory_type: 'preference', project_id: '', title: '', content: '' });
      setNotice('Saved AI memory rule.');
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleEditMemorySave(e) {
    e.preventDefault();
    if (!editTarget) return;
    setError(null);
    setBusyMemoryId(editTarget.id);
    try {
      const updated = await updateAIMemory(editTarget.id, {
        title: editTarget.title.trim(),
        content: editTarget.content.trim(),
      });
      setMemories((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setEditTarget(null);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyMemoryId(null);
    }
  }

  async function handleInspectRules() {
    if (!rulesTargetProject) return;
    setError(null);
    try {
      const res = await readProjectRulesFile(Number(rulesTargetProject));
      setRulesPreview(res);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleSyncRules() {
    if (!rulesTargetProject) return;
    setError(null);
    setNotice(null);
    try {
      const res = await syncMemoryToRulesFile(Number(rulesTargetProject), rulesFileType);
      setNotice(`Synced ${res.rules_count} active rule(s) into ${res.target_file}.`);
      await handleInspectRules();
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  const proposedMemories = useMemo(
    () => memories.filter((m) => m.status === 'proposed'),
    [memories]
  );

  const activeMemories = useMemo(
    () => memories.filter((m) => m.status !== 'proposed'),
    [memories]
  );

  const categories = useMemo(() => {
    const s = new Set(permissions.map((p) => p.category).filter(Boolean));
    return ['all', ...Array.from(s).sort()];
  }, [permissions]);

  const filteredPermissions = useMemo(() => {
    const q = permSearch.trim().toLowerCase();
    return permissions.filter((p) => {
      if (permCategoryFilter !== 'all' && p.category !== permCategoryFilter) return false;
      if (!q) return true;
      return (
        p.tool_id.toLowerCase().includes(q) ||
        String(p.description || '').toLowerCase().includes(q)
      );
    });
  }, [permissions, permCategoryFilter, permSearch]);

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Security Permissions, Memory &amp; Audit Log</h1>
          <p className="ds-page-subtitle">
            Control per-tool and per-project permissions (Level 3 destructive actions never skip
            confirmation), sync project rule files, and inspect execution logs.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => setRevokeConfirm(true)}>
          <ShieldOff size={13} />
          <span>Revoke All Auto-Approve</span>
        </Button>
      </div>

      <AssistantNav />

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
          </span>
          <button type="button" className="ds-ai-banner__close" onClick={() => setNotice(null)} aria-label="Dismiss notice">
            <X size={14} />
          </button>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton variant="table" count={4} label="Loading security matrix and memory records..." />
      ) : (
        <>
          {proposedMemories.length > 0 && (
            <Card title={`Proposed AI Memory Inbox (${proposedMemories.length})`}>
              <div className="ds-ai-approval-stack">
                {proposedMemories.map((pm) => (
                  <div key={pm.id} className="ds-ai-approval-card">
                    <div className="ds-ai-msg__head">
                      <strong>{pm.title}</strong>
                      <Badge variant="warning">{pm.memory_type}</Badge>
                    </div>
                    <p className="ds-muted-text">{pm.content}</p>
                    <div className="ds-ai-btn-row">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={async () => {
                          const upd = await approveProposedMemory(pm.id);
                          setMemories((prev) => prev.map((x) => (x.id === upd.id ? upd : x)));
                          setNotice(`Approved memory rule '${upd.title}'.`);
                        }}
                      >
                        <Check size={12} />
                        <span>Approve Memory</span>
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={async () => {
                          await rejectProposedMemory(pm.id);
                          setMemories((prev) => prev.filter((x) => x.id !== pm.id));
                        }}
                      >
                        <X size={12} />
                        <span>Dismiss</span>
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <Card
            title="User-Controlled AI Memory"
            subtitle="Secrets, passwords, API keys, and tokens are blocked automatically from AI memory."
          >
            <form className="ds-ai-mem-form" onSubmit={handleAddMemory}>
              <label className="ds-field">
                <span>Scope</span>
                <select
                  className="ds-input"
                  value={memForm.memory_type}
                  onChange={(e) => setMemForm((p) => ({ ...p, memory_type: e.target.value }))}
                >
                  <option value="preference">User Preference</option>
                  <option value="project">Project Convention</option>
                  <option value="long_term">Long-Term Note</option>
                </select>
              </label>
              {memForm.memory_type === 'project' && (
                <label className="ds-field">
                  <span>Project</span>
                  <select
                    className="ds-input"
                    value={memForm.project_id}
                    onChange={(e) => setMemForm((p) => ({ ...p, project_id: e.target.value }))}
                  >
                    <option value="">Select project...</option>
                    {projects.map((p) => (
                      <option key={p.id} value={String(p.id)}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label className="ds-field">
                <span>Title</span>
                <input
                  className="ds-input"
                  value={memForm.title}
                  onChange={(e) => setMemForm((p) => ({ ...p, title: e.target.value }))}
                  placeholder="e.g. FastAPI Service Layer Rule"
                  required
                />
              </label>
              <label className="ds-field">
                <span>Memory Content</span>
                <input
                  className="ds-input"
                  value={memForm.content}
                  onChange={(e) => setMemForm((p) => ({ ...p, content: e.target.value }))}
                  placeholder="Keep business logic inside services/, never route handlers."
                  required
                />
              </label>
              <Button type="submit" variant="primary" size="sm">
                <Plus size={13} />
                <span>Save Memory</span>
              </Button>
            </form>

            {activeMemories.length === 0 ? (
              <div className="ds-ai-empty ds-ai-table-gap">
                <p>No saved AI memory entries yet.</p>
              </div>
            ) : (
              <div className="ds-ai-table-scroll ds-ai-table-gap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Title</th>
                      <th>Content</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeMemories.map((m) => (
                      <tr key={m.id} className="ds-ai-table-row">
                        <td>
                          <Badge variant="neutral">{m.memory_type}</Badge>
                          {m.project_id != null && (
                            <span className="ds-ai-chip">
                              {projects.find((p) => p.id === m.project_id)?.name || `Project #${m.project_id}`}
                            </span>
                          )}
                        </td>
                        <td>
                          <strong>{m.title}</strong>
                        </td>
                        <td>{m.content}</td>
                        <td>
                          <span className={`ds-ai-chip ${m.enabled ? 'is-ok' : ''}`}>
                            {m.enabled ? 'Active' : 'Disabled'}
                          </span>
                        </td>
                        <td>
                          <div className="ds-ai-table-actions">
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyMemoryId === m.id}
                              onClick={async () => {
                                setError(null);
                                setBusyMemoryId(m.id);
                                try {
                                  const upd = await updateAIMemory(m.id, { enabled: !m.enabled });
                                  setMemories((prev) => prev.map((x) => (x.id === upd.id ? upd : x)));
                                } catch (err) {
                                  setError(normalizeApiError(err));
                                } finally {
                                  setBusyMemoryId(null);
                                }
                              }}
                            >
                              {m.enabled ? 'Disable' : 'Enable'}
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Edit memory ${m.title}`}
                              onClick={() => setEditTarget({ ...m })}
                            >
                              <Pencil size={13} />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              className="ds-ai-icon-btn is-danger"
                              aria-label={`Delete memory ${m.title}`}
                              onClick={() => setDeleteTarget(m)}
                            >
                              <Trash2 size={13} />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {projects.length > 0 && (
              <div className="ds-ai-inline-form is-mcp ds-ai-table-gap">
                <label className="ds-field">
                  <span>Project Rules Sync Target</span>
                  <select
                    className="ds-input"
                    value={rulesTargetProject}
                    onChange={(e) => setRulesTargetProject(e.target.value)}
                  >
                    {projects.map((p) => (
                      <option key={p.id} value={String(p.id)}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="ds-field">
                  <span>Rules Filename</span>
                  <select
                    className="ds-input mono"
                    value={rulesFileType}
                    onChange={(e) => setRulesFileType(e.target.value)}
                  >
                    <option value=".devstation-rules">.devstation-rules</option>
                    <option value="AGENTS.md">AGENTS.md</option>
                  </select>
                </label>
                <Button type="button" variant="secondary" size="sm" onClick={handleInspectRules}>
                  <Eye size={13} />
                  <span>Inspect Existing File</span>
                </Button>
                <Button type="button" variant="primary" size="sm" onClick={handleSyncRules}>
                  <FileCode2 size={13} />
                  <span>Export Active Rules</span>
                </Button>
              </div>
            )}

            {rulesPreview && (
              <div className="ds-ai-result-surface">
                <div className="ds-ai-result-surface__bar">
                  <span>Project Rules Files · {rulesPreview.project_name}</span>
                  <Button variant="ghost" size="sm" onClick={() => setRulesPreview(null)}>
                    Close
                  </Button>
                </div>
                <pre className="ds-ai-approval-diff">
                  {(rulesPreview.files || [])
                    .map((f) => `=== ${f.file} (${f.exists ? 'present' : 'not created'}) ===\n${f.content || '(empty)'}`)
                    .join('\n\n')}
                </pre>
              </div>
            )}
          </Card>

          <Card
            title="Tool Permission Matrix (Risk Levels 0–3)"
            action={
              <div className="ds-ai-btn-row">
                <select
                  className="ds-input"
                  value={selectedProjectScope}
                  onChange={(e) => handleScopeChange(e.target.value)}
                  aria-label="Permission project scope"
                >
                  <option value="">Global Defaults</option>
                  {projects.map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      Scope: {p.name}
                    </option>
                  ))}
                </select>
                <select
                  className="ds-input"
                  value={permCategoryFilter}
                  onChange={(e) => setPermCategoryFilter(e.target.value)}
                  aria-label="Permission category filter"
                >
                  {categories.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
                <input
                  className="ds-input"
                  value={permSearch}
                  onChange={(e) => setPermSearch(e.target.value)}
                  placeholder="Filter tools..."
                  aria-label="Filter tool permissions"
                />
              </div>
            }
          >
            <div className="ds-ai-table-scroll">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Tool ID</th>
                    <th>Risk Level</th>
                    <th>Enabled</th>
                    <th>Trusted Low-Risk Opt-In</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredPermissions.map((perm) => (
                    <tr key={perm.tool_id} className="ds-ai-table-row">
                      <td className="mono">{perm.tool_id}</td>
                      <td>
                        <span className={`ds-ai-chip ${getRiskChipClass(perm.risk_level)}`}>
                          Level {perm.risk_level}
                        </span>
                      </td>
                      <td>
                        <Button
                          variant={perm.enabled ? 'secondary' : 'ghost'}
                          size="sm"
                          onClick={async () => {
                            setError(null);
                            try {
                              const upd = await updateAIToolPermission(perm.tool_id, {
                                enabled: !perm.enabled,
                                project_id: selectedProjectScope ? Number(selectedProjectScope) : null,
                              });
                              setPermissions((prev) =>
                                prev.map((x) => (x.tool_id === upd.tool_id ? upd : x))
                              );
                            } catch (err) {
                              setError(normalizeApiError(err));
                            }
                          }}
                        >
                          {perm.enabled ? 'Enabled' : 'Disabled'}
                        </Button>
                      </td>
                      <td>
                        {perm.risk_level >= 3 ? (
                          <span className="ds-ai-chip is-err">
                            <ShieldAlert size={11} aria-hidden="true" />
                            Always Requires Confirmation
                          </span>
                        ) : perm.risk_level === 2 ? (
                          <Button
                            variant={perm.trusted_auto_approve ? 'primary' : 'secondary'}
                            size="sm"
                            onClick={async () => {
                              setError(null);
                              try {
                                const upd = await updateAIToolPermission(perm.tool_id, {
                                  trusted_auto_approve: !perm.trusted_auto_approve,
                                  project_id: selectedProjectScope ? Number(selectedProjectScope) : null,
                                });
                                setPermissions((prev) =>
                                  prev.map((x) => (x.tool_id === upd.tool_id ? upd : x))
                                );
                              } catch (err) {
                                setError(normalizeApiError(err));
                              }
                            }}
                          >
                            {perm.trusted_auto_approve ? 'Trusted (Auto)' : 'Prompt Required'}
                          </Button>
                        ) : (
                          <span className="ds-muted-text">Safe Read / Low-Risk</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card
            title="Immutable Tool Execution Audit Log"
            action={
              <Button
                variant="secondary"
                size="sm"
                onClick={async () => setExecutions(await fetchAIToolExecutions(50))}
              >
                <RefreshCw size={12} />
                <span>Refresh Log</span>
              </Button>
            }
          >
            {executions.length === 0 ? (
              <div className="ds-ai-empty">
                <p>No tool invocations recorded yet.</p>
              </div>
            ) : (
              <div className="ds-ai-table-scroll">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Tool</th>
                      <th>Risk</th>
                      <th>Status</th>
                      <th>Latency</th>
                      <th>Timestamp</th>
                      <th>Inspect</th>
                    </tr>
                  </thead>
                  <tbody>
                    {executions.map((ex) => (
                      <tr key={ex.id} className="ds-ai-table-row">
                        <td className="mono">{ex.tool_id}</td>
                        <td>
                          <span className={`ds-ai-chip ${getRiskChipClass(ex.risk_level)}`}>
                            L{ex.risk_level}
                          </span>
                        </td>
                        <td>
                          <Badge
                            variant={
                              ex.status === 'executed'
                                ? 'success'
                                : ex.status === 'failed'
                                  ? 'error'
                                  : 'warning'
                            }
                          >
                            {ex.status}
                          </Badge>
                        </td>
                        <td className="mono">
                          {ex.duration_ms != null ? `${ex.duration_ms}ms` : 'N/A'}
                        </td>
                        <td className="mono ds-muted-text">
                          {new Date(ex.executed_at).toLocaleString()}
                        </td>
                        <td>
                          <Button variant="ghost" size="sm" onClick={() => setAuditDetail(ex)}>
                            <Eye size={12} />
                            <span>Details</span>
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}

      <Modal
        open={Boolean(auditDetail)}
        title={`Execution Audit #${auditDetail?.id || ''} · ${auditDetail?.tool_id || ''}`}
        onClose={() => setAuditDetail(null)}
        maxWidth={560}
      >
        {auditDetail && (
          <div className="ds-ai-form-stack">
            <div className="ds-ai-btn-row">
              <Badge variant={auditDetail.status === 'executed' ? 'success' : 'error'}>
                {auditDetail.status}
              </Badge>
              <span className="ds-ai-chip">Risk L{auditDetail.risk_level}</span>
              {auditDetail.duration_ms != null && (
                <span className="ds-ai-chip mono">{auditDetail.duration_ms} ms</span>
              )}
            </div>
            {auditDetail.error_message && (
              <div className="ds-ai-banner is-error">{auditDetail.error_message}</div>
            )}
            <pre className="ds-ai-approval-diff">
              {JSON.stringify(
                {
                  arguments: auditDetail.arguments_json,
                  result_summary: auditDetail.result_summary_json,
                },
                null,
                2
              )}
            </pre>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(editTarget)}
        title="Edit AI Memory Rule"
        onClose={() => setEditTarget(null)}
        maxWidth={520}
      >
        {editTarget && (
          <form className="ds-ai-form-stack" onSubmit={handleEditMemorySave}>
            <label className="ds-field">
              <span>Title</span>
              <input
                className="ds-input"
                value={editTarget.title}
                onChange={(e) => setEditTarget((p) => ({ ...p, title: e.target.value }))}
                required
              />
            </label>
            <label className="ds-field">
              <span>Content</span>
              <textarea
                className="ds-input"
                rows={4}
                value={editTarget.content}
                onChange={(e) => setEditTarget((p) => ({ ...p, content: e.target.value }))}
                required
              />
            </label>
            <div className="ds-ai-btn-row">
              <Button type="button" variant="secondary" size="sm" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={busyMemoryId === editTarget.id}>
                {busyMemoryId === editTarget.id ? 'Saving...' : 'Save Rule'}
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <ConfirmDialog
        open={revokeConfirm}
        title="Revoke All Auto-Approve Tools?"
        message="Reset every Level 2 tool back to requiring explicit manual confirmation?"
        confirmLabel="Revoke All"
        onCancel={() => setRevokeConfirm(false)}
        onConfirm={async () => {
          setError(null);
          try {
            const res = await revokeAllToolAutoApprove();
            setRevokeConfirm(false);
            setNotice(`Revoked auto-approve on ${res.revoked_count} tool(s).`);
            setPermissions(
              await fetchAIToolPermissions(selectedProjectScope ? Number(selectedProjectScope) : null)
            );
          } catch (err) {
            setError(normalizeApiError(err));
          }
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete AI Memory?"
        message={`Delete memory rule "${deleteTarget?.title || ''}"? This cannot be undone.`}
        confirmLabel="Delete Memory"
        busy={busyMemoryId === deleteTarget?.id}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          const targetId = deleteTarget.id;
          setError(null);
          setBusyMemoryId(targetId);
          try {
            await deleteAIMemory(targetId);
            setMemories((prev) => prev.filter((x) => x.id !== targetId));
            setDeleteTarget(null);
          } catch (err) {
            setError(normalizeApiError(err));
          } finally {
            setBusyMemoryId(null);
          }
        }}
      />
    </div>
  );
}
