import {
  Check,
  Copy,
  Download,
  Eye,
  FileEdit,
  FolderGit2,
  Pencil,
  Plus,
  RotateCw,
  Send,
  Square,
  Trash2,
  Wrench,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  approveAIAction,
  cancelAIStream,
  createAIConversation,
  deleteAIConversation,
  executeAITool,
  fetchAIApprovals,
  fetchAIConversation,
  fetchAIConversations,
  fetchAIModels,
  fetchAIModes,
  fetchAIProviders,
  fetchAISettings,
  fetchAITools,
  fetchContextSources,
  getConversationExportUrl,
  normalizeApiError,
  previewAIContext,
  proposeAIFileEdit,
  rejectAIAction,
  sendAIMessage,
  streamAIMessage,
  updateAIConversation,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import { MarkdownMessage } from './MarkdownMessage';
import './Assistant.css';

export function AssistantWorkspacePage() {
  const { conversationId: routeConvId } = useParams();
  const navigate = useNavigate();

  const [settings, setSettings] = useState(null);
  const [providers, setProviders] = useState([]);
  const [models, setModels] = useState([]);
  const [modes, setModes] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [contextSources, setContextSources] = useState({ projects: [], workspaces: [] });
  const [tools, setTools] = useState([]);
  const [approvals, setApprovals] = useState([]);

  const [searchQuery, setSearchQuery] = useState('');
  const [promptInput, setPromptInput] = useState('');
  const [mode, setMode] = useState('general');
  const [providerId, setProviderId] = useState('');
  const [modelName, setModelName] = useState('');
  const [projectId, setProjectId] = useState('');
  const [workspaceId, setWorkspaceId] = useState('');
  const [contextScope, setContextScope] = useState('project');
  const [filePathsText, setFilePathsText] = useState('');
  const [selectedCode, setSelectedCode] = useState('');
  const [errorText, setErrorText] = useState('');
  const [includeGitDiff, setIncludeGitDiff] = useState(false);
  const [includeTerminal, setIncludeTerminal] = useState(false);
  const [includeServerLogs, setIncludeServerLogs] = useState(false);
  const [includeTests, setIncludeTests] = useState(false);
  const [includeDocs, setIncludeDocs] = useState(false);

  const [streaming, setStreaming] = useState(false);
  const [streamDraft, setStreamDraft] = useState('');
  const abortControllerRef = useRef(null);

  const [panelTab, setPanelTab] = useState('none'); // none | context | tools | edit
  const [previewModalData, setPreviewModalData] = useState(null);
  const [toolResult, setToolResult] = useState(null);
  const [selectedToolId, setSelectedToolId] = useState('projects.list');
  const [toolArgsText, setToolArgsText] = useState('{}');

  const [editProjectId, setEditProjectId] = useState('');
  const [editRelPath, setEditRelPath] = useState('');
  const [editNewContent, setEditNewContent] = useState('');
  const [editSummary, setEditSummary] = useState('Apply proposed code update');

  const [renamingId, setRenamingId] = useState(null);
  const [renameText, setRenameText] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const buildContextConfigObj = useCallback(
    () => ({
      project_ids: projectId ? [Number(projectId)] : [],
      workspace_id: workspaceId ? Number(workspaceId) : null,
      file_paths: filePathsText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      selected_code: selectedCode || null,
      error_text: errorText || null,
      include_git_diff: includeGitDiff,
      include_terminal_output: includeTerminal,
      include_server_logs: includeServerLogs,
      include_test_results: includeTests,
      include_docs: includeDocs,
    }),
    [
      projectId,
      workspaceId,
      filePathsText,
      selectedCode,
      errorText,
      includeGitDiff,
      includeTerminal,
      includeServerLogs,
      includeTests,
      includeDocs,
    ]
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAISettings().catch(() => null),
      fetchAIProviders().catch(() => []),
      fetchAIModels().catch(() => []),
      fetchAIModes().catch(() => []),
      fetchAIConversations().catch(() => []),
      fetchContextSources().catch(() => ({ projects: [], workspaces: [] })),
      fetchAITools().catch(() => []),
      fetchAIApprovals('pending').catch(() => []),
    ])
      .then(async ([sett, provs, mods, mds, convs, ctxSrc, tls, appr]) => {
        if (!active) return;
        setSettings(sett);
        setProviders(provs || []);
        setModels(mods || []);
        setModes(mds || []);
        setConversations(convs || []);
        setContextSources(ctxSrc || { projects: [], workspaces: [] });
        setTools(tls || []);
        setApprovals(appr || []);

        const defProvId = sett?.default_provider_id || provs?.find((p) => p.is_default)?.id || provs?.[0]?.id || '';
        setProviderId(defProvId ? String(defProvId) : '');
        const defModel = sett?.default_model || mods?.find((m) => m.is_default)?.model_id || mods?.[0]?.model_id || '';
        setModelName(defModel);

        const targetId = routeConvId || convs?.[0]?.id;
        if (targetId) {
          const detail = await fetchAIConversation(targetId).catch(() => null);
          if (active && detail) {
            setActiveConv(detail);
            setMode(detail.mode || 'general');
            if (detail.provider_id) setProviderId(String(detail.provider_id));
            if (detail.model_name) setModelName(detail.model_name);
            if (detail.project_id) setProjectId(String(detail.project_id));
            if (detail.workspace_id) setWorkspaceId(String(detail.workspace_id));
          }
        }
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
  }, [routeConvId]);

  const filteredConversations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => c.title.toLowerCase().includes(q));
  }, [conversations, searchQuery]);

  const modelsForSelectedProvider = useMemo(() => {
    if (!providerId) return models;
    return models.filter((m) => String(m.provider_id) === String(providerId));
  }, [models, providerId]);

  async function selectConversation(convId) {
    setError(null);
    const detail = await fetchAIConversation(convId);
    setActiveConv(detail);
    setMode(detail.mode || 'general');
    if (detail.provider_id) setProviderId(String(detail.provider_id));
    if (detail.model_name) setModelName(detail.model_name);
    if (detail.project_id) setProjectId(String(detail.project_id));
  }

  async function handleNewConversation() {
    setError(null);
    const created = await createAIConversation({
      title: 'New Conversation',
      mode,
      provider_id: providerId ? Number(providerId) : null,
      model_name: modelName || null,
      project_id: projectId ? Number(projectId) : null,
      workspace_id: workspaceId ? Number(workspaceId) : null,
      context_scope: contextScope,
      context_config: buildContextConfigObj(),
    });
    setConversations((prev) => [created, ...prev]);
    const detail = await fetchAIConversation(created.id);
    setActiveConv(detail);
    navigate(`/assistant/chat/${created.id}`);
  }

  async function ensureActiveConversationId() {
    if (activeConv?.id) return activeConv.id;
    const created = await createAIConversation({
      title: promptInput.trim().slice(0, 70) || 'New Conversation',
      mode,
      provider_id: providerId ? Number(providerId) : null,
      model_name: modelName || null,
      project_id: projectId ? Number(projectId) : null,
      workspace_id: workspaceId ? Number(workspaceId) : null,
      context_scope: contextScope,
      context_config: buildContextConfigObj(),
    });
    setConversations((prev) => [created, ...prev]);
    const detail = await fetchAIConversation(created.id);
    setActiveConv(detail);
    return created.id;
  }

  async function handleSendPrompt(overridePrompt = null) {
    const text = (overridePrompt !== null ? overridePrompt : promptInput).trim();
    if (!text) return;
    setError(null);
    setNotice(null);

    try {
      const convId = await ensureActiveConversationId();
      if (overridePrompt === null) setPromptInput('');
      const payload = {
        content: text,
        mode,
        provider_id: providerId ? Number(providerId) : null,
        model_name: modelName || null,
        context_config: buildContextConfigObj(),
      };

      if (settings?.stream_enabled !== false && typeof fetch !== 'undefined') {
        setStreaming(true);
        setStreamDraft('');
        const ctrl = new AbortController();
        abortControllerRef.current = ctrl;
        try {
          await streamAIMessage(convId, payload, {
            signal: ctrl.signal,
            onMeta: (evt) => {
              if (evt.user_message) {
                setActiveConv((prev) =>
                  prev ? { ...prev, messages: [...(prev.messages || []), evt.user_message] } : prev
                );
              }
            },
            onDelta: (chunk) => {
              setStreamDraft((prev) => prev + chunk);
            },
            onError: (msg) => {
              setError(msg);
            },
            onDone: async () => {
              setStreamDraft('');
              const refreshed = await fetchAIConversation(convId);
              setActiveConv(refreshed);
              const convList = await fetchAIConversations().catch(() => null);
              if (convList) setConversations(convList);
            },
          });
        } finally {
          setStreaming(false);
          abortControllerRef.current = null;
        }
      } else {
        await sendAIMessage(convId, payload);
        const refreshed = await fetchAIConversation(convId);
        setActiveConv(refreshed);
      }
    } catch (err) {
      if (err?.name !== 'AbortError') {
        setError(err?.message || normalizeApiError(err));
      }
    }
  }

  async function handleStopStreaming() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (activeConv?.id) {
      await cancelAIStream(activeConv.id).catch(() => {});
    }
    setStreaming(false);
  }

  async function handlePreviewContext() {
    setError(null);
    try {
      const res = await previewAIContext({
        project_id: projectId ? Number(projectId) : null,
        workspace_id: workspaceId ? Number(workspaceId) : null,
        context_scope: contextScope,
        config: buildContextConfigObj(),
      });
      setPreviewModalData(res);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleRunTool(e) {
    e.preventDefault();
    setError(null);
    setToolResult(null);
    try {
      const parsedArgs = toolArgsText.trim() ? JSON.parse(toolArgsText) : {};
      const res = await executeAITool(selectedToolId, parsedArgs, activeConv?.id || null);
      if (res.requires_approval && res.approval) {
        setApprovals((prev) => [res.approval, ...prev]);
        setNotice(`Approval requested for tool '${selectedToolId}'. Review and approve below.`);
      } else {
        setToolResult(res);
      }
    } catch (err) {
      setError(err?.message || normalizeApiError(err));
    }
  }

  async function handleProposeEdit(e) {
    e.preventDefault();
    setError(null);
    try {
      const created = await proposeAIFileEdit({
        project_id: Number(editProjectId || projectId),
        relative_path: editRelPath.trim(),
        new_content: editNewContent,
        summary: editSummary.trim(),
        conversation_id: activeConv?.id || null,
      });
      setApprovals((prev) => [created, ...prev]);
      setNotice(`Proposed edit diff ready for approval (${created.title}).`);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleApprove(approvalId) {
    setError(null);
    try {
      const updated = await approveAIAction(approvalId);
      setApprovals((prev) => prev.filter((a) => a.id !== approvalId));
      setNotice(`Executed approved action: ${updated.title}`);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleReject(approvalId) {
    await rejectAIAction(approvalId);
    setApprovals((prev) => prev.filter((a) => a.id !== approvalId));
    setNotice('Pending AI action rejected.');
  }

  async function handleRenameSubmit(convId) {
    const clean = renameText.trim();
    setRenamingId(null);
    if (!clean) return;
    const updated = await updateAIConversation(convId, { title: clean });
    setConversations((prev) => prev.map((c) => (c.id === convId ? updated : c)));
    if (activeConv?.id === convId) {
      setActiveConv((prev) => ({ ...prev, title: clean }));
    }
  }

  const lastUserMsg = useMemo(() => {
    const msgs = activeConv?.messages || [];
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      if (msgs[i].role === 'user') return msgs[i];
    }
    return null;
  }, [activeConv]);

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Developer Assistant</h1>
          <p className="ds-page-subtitle">
            Optional, project-aware assistant across Ollama, OpenAI, Anthropic, and Gemini with secret redaction & approval gates.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button variant="primary" size="sm" onClick={handleNewConversation}>
            <Plus size={14} /> New Chat
          </Button>
        </div>
      </div>

      <AssistantNav />

      {settings && !settings.enabled && (
        <div className="ds-banner ds-banner--warn">
          <span>AI Assistant is currently disabled in settings. Enable it in </span>
          <Link to="/assistant/settings" className="ds-table__link">AI Settings</Link>
          <span> when ready. All core DevStation tools continue working normally.</span>
        </div>
      )}

      {providers.length === 0 && !loading && (
        <div className="ds-banner ds-banner--info">
          <span>No AI provider configured yet. Configure local Ollama or an API provider in </span>
          <Link to="/assistant/providers" className="ds-table__link">Providers &amp; Models</Link>.
        </div>
      )}

      {error && <div className="ds-banner ds-banner--error" role="alert">{error}</div>}
      {notice && <div className="ds-banner ds-banner--info" role="status">{notice}</div>}

      {approvals.length > 0 && (
        <Card title={`Pending AI Approvals (${approvals.length})`} subtitle="Side-effect tools & file edits require explicit user review before execution">
          {approvals.map((app) => (
            <div key={app.id} className="ds-ai-msg" style={{ marginBottom: 8 }}>
              <div className="ds-ai-msg__head">
                <strong>{app.title}</strong>
                <Badge variant="warning">{app.action_type}</Badge>
              </div>
              <p className="ds-muted-text">{app.summary}</p>
              {app.diff_preview && <pre className="ds-ai-approval-diff">{app.diff_preview}</pre>}
              <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                <Button variant="primary" size="sm" onClick={() => handleApprove(app.id)}>
                  <Check size={12} /> Approve &amp; Execute
                </Button>
                <Button variant="secondary" size="sm" onClick={() => handleReject(app.id)}>
                  <X size={12} /> Reject
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading AI Workspace..." />
      ) : (
        <div className="ds-ai-layout">
          <Card className="ds-ai-sidebar">
            <input
              className="ds-input"
              placeholder="Search conversations..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            <div className="ds-ai-conv-list">
              {filteredConversations.length === 0 ? (
                <p className="ds-muted-text">No conversations yet.</p>
              ) : (
                filteredConversations.map((c) => (
                  <div
                    key={c.id}
                    className={`ds-ai-conv-item ${activeConv?.id === c.id ? 'ds-ai-conv-item--active' : ''}`}
                  >
                    {renamingId === c.id ? (
                      <input
                        autoFocus
                        className="ds-input"
                        value={renameText}
                        onChange={(e) => setRenameText(e.target.value)}
                        onBlur={() => handleRenameSubmit(c.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') handleRenameSubmit(c.id);
                          if (e.key === 'Escape') setRenamingId(null);
                        }}
                      />
                    ) : (
                      <button
                        type="button"
                        className="ds-ai-conv-item__btn"
                        onClick={() => selectConversation(c.id)}
                        title={c.title}
                      >
                        {c.title}
                      </button>
                    )}
                    <button
                      type="button"
                      className="ds-icon-btn"
                      onClick={() => {
                        setRenamingId(c.id);
                        setRenameText(c.title);
                      }}
                      title="Rename conversation"
                    >
                      <Pencil size={12} />
                    </button>
                    <button
                      type="button"
                      className="ds-icon-btn"
                      onClick={() => setDeleteTarget(c)}
                      title="Delete conversation"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                ))
              )}
            </div>
          </Card>

          <div className="ds-ai-main">
            <Card>
              <div className="ds-ai-controls">
                <select aria-label="Assistant Mode" className="ds-input" value={mode} onChange={(e) => setMode(e.target.value)}>
                  {modes.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="AI Provider"
                  className="ds-input"
                  value={providerId}
                  onChange={(e) => {
                    const pid = e.target.value;
                    setProviderId(pid);
                    const firstMod = models.find((m) => String(m.provider_id) === String(pid));
                    setModelName(firstMod?.model_id || '');
                  }}
                >
                  <option value="">Select Provider</option>
                  {providers.map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name} ({p.provider_type})
                    </option>
                  ))}
                </select>

                <select aria-label="AI Model" className="ds-input" value={modelName} onChange={(e) => setModelName(e.target.value)}>
                  <option value="">Select Model</option>
                  {modelsForSelectedProvider.map((m) => (
                    <option key={`${m.provider_id}-${m.model_id}`} value={m.model_id}>
                      {m.model_id}
                    </option>
                  ))}
                </select>

                <Button
                  variant={panelTab === 'context' ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => setPanelTab((p) => (p === 'context' ? 'none' : 'context'))}
                >
                  <FolderGit2 size={13} /> Context
                </Button>
                <Button
                  variant={panelTab === 'tools' ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => setPanelTab((p) => (p === 'tools' ? 'none' : 'tools'))}
                >
                  <Wrench size={13} /> Tools
                </Button>
                <Button
                  variant={panelTab === 'edit' ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => setPanelTab((p) => (p === 'edit' ? 'none' : 'edit'))}
                >
                  <FileEdit size={13} /> Propose Edit
                </Button>
                {activeConv?.id && (
                  <a
                    href={getConversationExportUrl(activeConv.id)}
                    download={`ai_conversation_${activeConv.id}.md`}
                    className="ds-btn ds-btn--ghost ds-btn--sm"
                  >
                    <Download size={13} /> Export
                  </a>
                )}
              </div>

              {panelTab === 'context' && (
                <div className="ds-ai-context-box" style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid #27272a' }}>
                  <div className="ds-form-grid">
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
                      <span>Context Scope</span>
                      <select className="ds-input" value={contextScope} onChange={(e) => setContextScope(e.target.value)}>
                        <option value="project">Selected Project</option>
                        <option value="workspace">Selected Workspace</option>
                        <option value="conversation">Current Conversation</option>
                        <option value="message">Current Message Only</option>
                      </select>
                    </label>
                  </div>
                  {contextScope === 'workspace' && (
                    <label className="ds-field">
                      <span>Workspace</span>
                      <select className="ds-input" value={workspaceId} onChange={(e) => setWorkspaceId(e.target.value)}>
                        <option value="">Select Workspace</option>
                        {(contextSources.workspaces || []).map((w) => (
                          <option key={w.id} value={String(w.id)}>
                            {w.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  <label className="ds-field">
                    <span>Specific Relative File Paths (comma-separated)</span>
                    <input
                      className="ds-input mono"
                      value={filePathsText}
                      onChange={(e) => setFilePathsText(e.target.value)}
                      placeholder="src/App.jsx, agent/main.py"
                    />
                  </label>
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Selected Code Snippet</span>
                      <textarea className="ds-input mono" rows={2} value={selectedCode} onChange={(e) => setSelectedCode(e.target.value)} />
                    </label>
                    <label className="ds-field">
                      <span>Error / Stack Trace</span>
                      <textarea className="ds-input mono" rows={2} value={errorText} onChange={(e) => setErrorText(e.target.value)} />
                    </label>
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
                    <label className="ds-checkbox"><input type="checkbox" checked={includeGitDiff} onChange={(e) => setIncludeGitDiff(e.target.checked)} /><span>Git Diff</span></label>
                    <label className="ds-checkbox"><input type="checkbox" checked={includeTerminal} onChange={(e) => setIncludeTerminal(e.target.checked)} /><span>Terminal Output</span></label>
                    <label className="ds-checkbox"><input type="checkbox" checked={includeServerLogs} onChange={(e) => setIncludeServerLogs(e.target.checked)} /><span>Server Logs</span></label>
                    <label className="ds-checkbox"><input type="checkbox" checked={includeTests} onChange={(e) => setIncludeTests(e.target.checked)} /><span>Test Results</span></label>
                    <label className="ds-checkbox"><input type="checkbox" checked={includeDocs} onChange={(e) => setIncludeDocs(e.target.checked)} /><span>Docs</span></label>
                    <Button variant="secondary" size="sm" onClick={handlePreviewContext}>
                      <Eye size={13} /> Preview Sent Context
                    </Button>
                  </div>
                </div>
              )}

              {panelTab === 'tools' && (
                <form className="ds-ai-tools-box" style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid #27272a' }} onSubmit={handleRunTool}>
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Controlled DevStation Tool</span>
                      <select className="ds-input" value={selectedToolId} onChange={(e) => setSelectedToolId(e.target.value)}>
                        {tools.map((t) => (
                          <option key={t.tool_id} value={t.tool_id}>
                            {t.tool_id} {t.requires_approval ? '(Approval Required)' : '(Read-only)'}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="ds-field">
                      <span>Arguments (JSON)</span>
                      <input className="ds-input mono" value={toolArgsText} onChange={(e) => setToolArgsText(e.target.value)} />
                    </label>
                  </div>
                  <div>
                    <Button type="submit" variant="primary" size="sm">Run / Request Tool</Button>
                  </div>
                  {toolResult && (
                    <pre className="ds-ai-approval-diff">{JSON.stringify(toolResult, null, 2)}</pre>
                  )}
                </form>
              )}

              {panelTab === 'edit' && (
                <form className="ds-ai-tools-box" style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid #27272a' }} onSubmit={handleProposeEdit}>
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Target Project</span>
                      <select className="ds-input" value={editProjectId || projectId} onChange={(e) => setEditProjectId(e.target.value)}>
                        <option value="">Select Project</option>
                        {(contextSources.projects || []).map((p) => (
                          <option key={p.id} value={String(p.id)}>{p.name}</option>
                        ))}
                      </select>
                    </label>
                    <label className="ds-field">
                      <span>Relative Path</span>
                      <input className="ds-input mono" value={editRelPath} onChange={(e) => setEditRelPath(e.target.value)} placeholder="src/example.py" required />
                    </label>
                  </div>
                  <label className="ds-field">
                    <span>Change Summary</span>
                    <input className="ds-input" value={editSummary} onChange={(e) => setEditSummary(e.target.value)} />
                  </label>
                  <label className="ds-field">
                    <span>Proposed File Content</span>
                    <textarea className="ds-input mono" rows={4} value={editNewContent} onChange={(e) => setEditNewContent(e.target.value)} required />
                  </label>
                  <div>
                    <Button type="submit" variant="primary" size="sm">Generate Diff Preview for Approval</Button>
                  </div>
                </form>
              )}
            </Card>

            <Card title={activeConv?.title || 'Start a Conversation'}>
              <div className="ds-ai-messages">
                {(activeConv?.messages || []).length === 0 && !streamDraft ? (
                  <div className="ds-empty-box">
                    Ask a question about your architecture, paste an error trace, or enable Git diff / server logs in the <strong>Context</strong> drawer above.
                  </div>
                ) : (
                  (activeConv?.messages || []).map((msg) => (
                    <div key={msg.id} className={`ds-ai-msg ds-ai-msg--${msg.role}`}>
                      <div className="ds-ai-msg__head">
                        <div className="ds-ai-msg__meta">
                          <strong>{msg.role === 'user' ? 'You' : msg.model_name || 'DevStation AI'}</strong>
                          {msg.mode && <Badge variant="neutral">{msg.mode}</Badge>}
                          {msg.input_tokens != null && (
                            <span className="mono">
                              {msg.input_tokens} in / {msg.output_tokens} out {msg.tokens_estimated ? '(est)' : ''}
                            </span>
                          )}
                          {msg.latency_ms != null && <span className="mono">{msg.latency_ms}ms</span>}
                        </div>
                        {msg.role === 'assistant' && msg.content && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => navigator?.clipboard?.writeText(msg.content)}
                            title="Copy response"
                          >
                            <Copy size={12} /> Copy
                          </Button>
                        )}
                      </div>
                      {msg.error_message ? (
                        <div className="ds-banner ds-banner--error">{msg.error_message}</div>
                      ) : (
                        <MarkdownMessage content={msg.content} />
                      )}
                      {msg.context_summary?.length > 0 && (
                        <div className="ds-ai-msg__ctx">
                          {msg.context_summary.map((ctx, i) => (
                            <Badge key={`${ctx.label}-${i}`} variant="neutral">
                              {ctx.label} ({ctx.char_count} chars)
                            </Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
                {streaming && (
                  <div className="ds-ai-msg ds-ai-msg--assistant">
                    <div className="ds-ai-msg__head">
                      <strong>{modelName || 'Streaming...'}</strong>
                      <Badge variant="active">Streaming</Badge>
                    </div>
                    <MarkdownMessage content={streamDraft || 'Thinking...'} />
                  </div>
                )}
              </div>

              <form
                className="ds-ai-composer"
                style={{ marginTop: 12 }}
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendPrompt();
                }}
              >
                <textarea
                  className="ds-input"
                  rows={3}
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  placeholder="Ask DevStation AI (suggestions never modify files without your approval)..."
                  disabled={streaming || (settings && !settings.enabled)}
                />
                <div className="ds-ai-composer__actions">
                  <div style={{ display: 'flex', gap: 6 }}>
                    {lastUserMsg && !streaming && (
                      <Button type="button" variant="secondary" size="sm" onClick={() => handleSendPrompt(lastUserMsg.content)}>
                        <RotateCw size={12} /> Regenerate / Retry
                      </Button>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    {streaming ? (
                      <Button type="button" variant="secondary" size="sm" onClick={handleStopStreaming}>
                        <Square size={12} /> Stop Generation
                      </Button>
                    ) : (
                      <Button
                        type="submit"
                        variant="primary"
                        size="sm"
                        disabled={!promptInput.trim() || (settings && !settings.enabled)}
                      >
                        <Send size={13} /> Send Prompt
                      </Button>
                    )}
                  </div>
                </div>
              </form>
            </Card>
          </div>
        </div>
      )}

      <Modal open={Boolean(previewModalData)} title="Context Transparency Preview" onClose={() => setPreviewModalData(null)} maxWidth={700}>
        {previewModalData && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {previewModalData.external_data_warning && (
              <div className="ds-banner ds-banner--warn">{previewModalData.external_data_warning}</div>
            )}
            <div className="ds-muted-text">
              Total: {previewModalData.total_chars} chars · Redacted Secrets: {previewModalData.total_redactions}
            </div>
            {previewModalData.excluded_files?.length > 0 && (
              <div className="ds-banner ds-banner--info">
                Excluded: {previewModalData.excluded_files.join(', ')}
              </div>
            )}
            <pre className="ds-ai-approval-diff" style={{ maxHeight: 340 }}>
              {previewModalData.rendered_context || 'No context selected (message-only mode).'}
            </pre>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Conversation?"
        message={`Delete conversation "${deleteTarget?.title || ''}"? All messages in this conversation will be permanently removed.`}
        confirmLabel="Delete"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          await deleteAIConversation(deleteTarget.id);
          setConversations((prev) => prev.filter((c) => c.id !== deleteTarget.id));
          if (activeConv?.id === deleteTarget.id) setActiveConv(null);
          setDeleteTarget(null);
        }}
      />
    </div>
  );
}
