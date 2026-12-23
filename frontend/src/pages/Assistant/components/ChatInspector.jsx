import {
  Check,
  Database,
  Eye,
  FileEdit,
  History,
  RotateCcw,
  ShieldAlert,
  Wrench,
  X,
} from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { DiffPreview } from './DiffPreview';

export function ChatInspector({
  open,
  tab,
  onTabChange,
  onClose,
  mode,
  setMode,
  modes = [],
  providerId,
  setProviderId,
  providers = [],
  modelName,
  setModelName,
  modelsForSelectedProvider = [],
  projectId,
  setProjectId,
  workspaceId,
  setWorkspaceId,
  contextSources = { projects: [], workspaces: [] },
  contextScope,
  setContextScope,
  filePathsText,
  setFilePathsText,
  selectedCode,
  setSelectedCode,
  errorText,
  setErrorText,
  contextToggleItems = [],
  onPreviewContext,
  onIndexProject,
  indexStats = null,
  tools = [],
  selectedToolId,
  setSelectedToolId,
  toolArgsText,
  setToolArgsText,
  onRunTool,
  toolResult,
  editProjectId,
  setEditProjectId,
  editRelPath,
  setEditRelPath,
  editSummary,
  setEditSummary,
  editNewContent,
  setEditNewContent,
  onProposeEdit,
  approvals = [],
  onApprove,
  onReject,
  snapshots = [],
  onUndoSnapshot,
  busyAction = false,
}) {
  const [selectedHunksMap, setSelectedHunksMap] = useState({});

  if (!open) return null;

  function toggleApprovalHunk(appId, hunkIdx, totalHunks) {
    setSelectedHunksMap((prev) => {
      const current = prev[appId] ?? Array.from({ length: totalHunks }, (_, i) => i);
      const exists = current.includes(hunkIdx);
      const next = exists ? current.filter((h) => h !== hunkIdx) : [...current, hunkIdx].sort((a, b) => a - b);
      return { ...prev, [appId]: next };
    });
  }

  return (
    <aside className="ds-ai-inspector" aria-label="AI Workspace Inspector">
      <div className="ds-ai-inspector__head">
        <div className="ds-ai-inspector__tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'context'}
            className={`ds-ai-inspector__tab ${tab === 'context' ? 'is-active' : ''}`}
            onClick={() => onTabChange('context')}
          >
            Context
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'tools'}
            className={`ds-ai-inspector__tab ${tab === 'tools' ? 'is-active' : ''}`}
            onClick={() => onTabChange('tools')}
          >
            Tools
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'edit'}
            className={`ds-ai-inspector__tab ${tab === 'edit' ? 'is-active' : ''}`}
            onClick={() => onTabChange('edit')}
          >
            Edit &amp; Undo
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'approvals'}
            className={`ds-ai-inspector__tab ${tab === 'approvals' ? 'is-active' : ''}`}
            onClick={() => onTabChange('approvals')}
          >
            Gates{approvals.length > 0 ? ` (${approvals.length})` : ''}
          </button>
        </div>
        <button
          type="button"
          className="ds-ai-banner__close"
          onClick={onClose}
          aria-label="Close inspector"
        >
          <X size={14} />
        </button>
      </div>

      <div className="ds-ai-inspector__body">
        {tab === 'context' && (
          <div className="ds-ai-form-stack">
            <label className="ds-field">
              <span>Assistant Mode</span>
              <select className="ds-input" value={mode} onChange={(e) => setMode(e.target.value)}>
                {modes.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="ds-field">
              <span>Provider</span>
              <select
                className="ds-input"
                value={providerId}
                onChange={(e) => {
                  setProviderId(e.target.value);
                  const prov = providers.find((p) => String(p.id) === e.target.value);
                  if (prov?.default_model) setModelName(prov.default_model);
                }}
              >
                <option value="">Default Provider</option>
                {providers.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name} ({p.provider_type})
                  </option>
                ))}
              </select>
            </label>

            <label className="ds-field">
              <span>Model</span>
              <select className="ds-input mono" value={modelName} onChange={(e) => setModelName(e.target.value)}>
                <option value="">Auto</option>
                {modelsForSelectedProvider.map((m) => (
                  <option key={`${m.provider_id}-${m.model_id}`} value={m.model_id}>
                    {m.model_id}
                  </option>
                ))}
              </select>
            </label>

            <div className="ds-ai-form-grid-2">
              <label className="ds-field">
                <span>Project</span>
                <select className="ds-input" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                  <option value="">None</option>
                  {(contextSources.projects || []).map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="ds-field">
                <span>Workspace</span>
                <select
                  className="ds-input"
                  value={workspaceId}
                  onChange={(e) => setWorkspaceId(e.target.value)}
                >
                  <option value="">None</option>
                  {(contextSources.workspaces || []).map((w) => (
                    <option key={w.id} value={String(w.id)}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="ds-field">
              <span>Context Scope</span>
              <select className="ds-input" value={contextScope} onChange={(e) => setContextScope(e.target.value)}>
                <option value="message">Message Only (No History/Repo)</option>
                <option value="conversation">Current Conversation</option>
                <option value="project">Project + Explicit Sources</option>
                <option value="workspace">Workspace Multi-Project</option>
              </select>
            </label>

            <div className="ds-ai-chip-row">
              {contextToggleItems.map((item) => (
                <label
                  key={item.label}
                  className={`ds-ai-toggle-chip ${item.checked ? 'is-checked' : ''}`}
                >
                  <input
                    type="checkbox"
                    checked={item.checked}
                    onChange={(e) => item.setter(e.target.checked)}
                  />
                  <span>{item.label}</span>
                </label>
              ))}
            </div>

            <label className="ds-field">
              <span>Explicit Files (relative paths, comma-separated)</span>
              <input
                className="ds-input mono"
                value={filePathsText}
                onChange={(e) => setFilePathsText(e.target.value)}
                placeholder="src/main.py, README.md"
              />
            </label>

            <label className="ds-field">
              <span>Selected Code Snippet</span>
              <textarea
                className="ds-input mono"
                rows={3}
                value={selectedCode}
                onChange={(e) => setSelectedCode(e.target.value)}
                placeholder="Paste specific code..."
              />
            </label>

            <label className="ds-field">
              <span>Error / Stack Trace</span>
              <textarea
                className="ds-input mono"
                rows={3}
                value={errorText}
                onChange={(e) => setErrorText(e.target.value)}
                placeholder="Paste error trace..."
              />
            </label>

            <div className="ds-ai-btn-row">
              <Button type="button" variant="secondary" size="sm" onClick={onPreviewContext}>
                <Eye size={13} />
                <span>Preview Sent Context</span>
              </Button>
              {projectId && onIndexProject && (
                <Button type="button" variant="ghost" size="sm" onClick={() => onIndexProject(Number(projectId))}>
                  <Database size={13} />
                  <span>Index Files</span>
                </Button>
              )}
            </div>
            {indexStats && (
              <div className="ds-muted-text mono">
                Local index: {indexStats.files_count} files · {indexStats.chunks_count} chunks
              </div>
            )}
          </div>
        )}

        {tab === 'tools' && (
          <form className="ds-ai-form-stack" onSubmit={onRunTool}>
            <label className="ds-field">
              <span>DevStation Tool</span>
              <select
                className="ds-input mono"
                value={selectedToolId}
                onChange={(e) => setSelectedToolId(e.target.value)}
              >
                {tools.map((t) => (
                  <option key={t.tool_id} value={t.tool_id}>
                    {t.tool_id} (L{t.risk_level} · {t.requires_approval ? 'approval' : 'auto'})
                  </option>
                ))}
              </select>
            </label>
            <label className="ds-field">
              <span>JSON Arguments</span>
              <textarea
                className="ds-input mono"
                rows={4}
                value={toolArgsText}
                onChange={(e) => setToolArgsText(e.target.value)}
              />
            </label>
            <div className="ds-ai-btn-row">
              <Button type="submit" variant="primary" size="sm">
                <Wrench size={13} />
                <span>Execute Tool</span>
              </Button>
            </div>
            {toolResult && (
              <pre className="ds-ai-toolcard__pre">{JSON.stringify(toolResult, null, 2)}</pre>
            )}
          </form>
        )}

        {tab === 'edit' && (
          <div className="ds-ai-form-stack">
            <form className="ds-ai-form-stack" onSubmit={onProposeEdit}>
              <label className="ds-field">
                <span>Target Project</span>
                <select
                  className="ds-input"
                  value={editProjectId || projectId}
                  onChange={(e) => setEditProjectId(e.target.value)}
                >
                  <option value="">Select project...</option>
                  {(contextSources.projects || []).map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="ds-field">
                <span>Relative File Path</span>
                <input
                  className="ds-input mono"
                  value={editRelPath}
                  onChange={(e) => setEditRelPath(e.target.value)}
                  placeholder="src/example.py"
                  required
                />
              </label>
              <label className="ds-field">
                <span>Summary</span>
                <input
                  className="ds-input"
                  value={editSummary}
                  onChange={(e) => setEditSummary(e.target.value)}
                />
              </label>
              <label className="ds-field">
                <span>Proposed File Content</span>
                <textarea
                  className="ds-input mono"
                  rows={5}
                  value={editNewContent}
                  onChange={(e) => setEditNewContent(e.target.value)}
                  required
                />
              </label>
              <Button type="submit" variant="primary" size="sm">
                <FileEdit size={13} />
                <span>Generate Diff Preview for Approval</span>
              </Button>
            </form>

            {snapshots.length > 0 && (
              <div className="ds-ai-snapshots">
                <div className="ds-ai-snapshots__head">
                  <History size={13} />
                  <span>Applied File Snapshots</span>
                </div>
                {snapshots.slice(0, 6).map((snap) => (
                  <div key={snap.id} className="ds-ai-snapshot-item">
                    <div className="ds-ai-snapshot-item__meta">
                      <span className="mono">{snap.relative_path}</span>
                      <Badge variant={snap.reverted ? 'neutral' : 'success'}>
                        {snap.reverted ? 'Reverted' : 'Applied'}
                      </Badge>
                    </div>
                    {!snap.reverted && (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        disabled={busyAction}
                        onClick={() => onUndoSnapshot?.(snap.id)}
                      >
                        <RotateCcw size={12} />
                        <span>Undo</span>
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === 'approvals' && (
          <div className="ds-ai-approval-stack">
            {approvals.length === 0 ? (
              <div className="ds-ai-empty">
                <p>No pending approval gates right now.</p>
              </div>
            ) : (
              approvals.map((app) => {
                const hunkMatches = app.diff_preview ? (app.diff_preview.match(/^@@/gm) || []).length : 0;
                const selectedHunks = selectedHunksMap[app.id] || null;
                return (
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
                        selectableHunks={hunkMatches > 1}
                        selectedHunks={selectedHunks}
                        onToggleHunk={(idx) => toggleApprovalHunk(app.id, idx, hunkMatches)}
                      />
                    )}
                    <div className="ds-ai-btn-row">
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={busyAction}
                        onClick={() => onApprove(app.id, selectedHunks)}
                      >
                        <Check size={12} />
                        <span>Approve &amp; Execute</span>
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busyAction}
                        onClick={() => onReject(app.id)}
                      >
                        <X size={12} />
                        <span>Reject</span>
                      </Button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </div>
    </aside>
  );
}
