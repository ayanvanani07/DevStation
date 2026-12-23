import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  FileEdit,
  FolderGit2,
  Info,
  MessageSquare,
  Pencil,
  Plus,
  RotateCw,
  Search,
  Send,
  ShieldAlert,
  Square,
  Trash2,
  User,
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
  const copyTimerRef = useRef(null);
  const [copiedMsgId, setCopiedMsgId] = useState(null);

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

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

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

        const defProvId =
          sett?.default_provider_id ||
          provs?.find((p) => p.is_default)?.id ||
          provs?.[0]?.id ||
          '';
        setProviderId(defProvId ? String(defProvId) : '');
        const defModel =
          sett?.default_model ||
          mods?.find((m) => m.is_default)?.model_id ||
          mods?.[0]?.model_id ||
          '';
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
                  prev
                    ? { ...prev, messages: [...(prev.messages || []), evt.user_message] }
                    : prev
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
      await cancelAIStream(activeConv.id).catch(() => { });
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
        setNotice(
          `Approval requested for tool '${selectedToolId}'. Review and approve above.`
        );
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

  async function handleCopyMessage(msg) {
    try {
      await navigator?.clipboard?.writeText(msg.content);
      setCopiedMsgId(msg.id);
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
      copyTimerRef.current = window.setTimeout(() => setCopiedMsgId(null), 1500);
    } catch {
      // Ignore clipboard failures
    }
  }

  const lastUserMsg = useMemo(() => {
    const msgs = activeConv?.messages || [];
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      if (msgs[i].role === 'user') return msgs[i];
    }
    return null;
  }, [activeConv]);

  const contextToggleItems = [
    { label: 'Git Diff', checked: includeGitDiff, setter: setIncludeGitDiff },
    { label: 'Terminal Output', checked: includeTerminal, setter: setIncludeTerminal },
    { label: 'Server Logs', checked: includeServerLogs, setter: setIncludeServerLogs },
    { label: 'Test Results', checked: includeTests, setter: setIncludeTests },
    { label: 'Docs', checked: includeDocs, setter: setIncludeDocs },
  ];

  const activeContextCount = contextToggleItems.filter((item) => item.checked).length +
    (filePathsText.trim() ? 1 : 0) +
    (selectedCode.trim() ? 1 : 0) +
    (errorText.trim() ? 1 : 0);

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Developer Assistant</h1>
          <p className="ds-page-subtitle">
            Optional, project-aware assistant across Ollama, OpenAI, Anthropic, and Gemini with
            secret redaction &amp; approval gates.
          </p>
        </div>
        <div className="ds-ai-header-actions">
          <Button variant="primary" size="sm" onClick={handleNewConversation}>
            <Plus size={14} />
            <span>New Chat</span>
          </Button>
        </div>
      </div>

      <AssistantNav />

      {settings && !settings.enabled && (
        <div className="ds-ai-banner is-warn" role="status">
          <span className="ds-ai-banner__main">
            <AlertTriangle size={15} />
            <span>
              AI Assistant is currently disabled. Enable it in{' '}
              <Link to="/assistant/settings" className="ds-ai-banner__link">
                AI Settings
              </Link>{' '}
              when ready. All core DevStation tools continue working normally.
            </span>
          </span>
        </div>
      )}

      {providers.length === 0 && !loading && (
        <div className="ds-ai-banner is-info" role="status">
          <span className="ds-ai-banner__main">
            <Info size={15} />
            <span>
              No AI provider configured yet. Configure local Ollama or an API provider in{' '}
              <Link to="/assistant/providers" className="ds-ai-banner__link">
                Providers &amp; Models
              </Link>
              .
            </span>
          </span>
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
        <Card
          title={`Pending AI Approvals (${approvals.length})`}
          subtitle="Side-effect tools & file edits require explicit user review before execution"
        >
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
                  <pre className="ds-ai-approval-diff">{app.diff_preview}</pre>
                )}
                <div className="ds-ai-btn-row">
                  <Button variant="primary" size="sm" onClick={() => handleApprove(app.id)}>
                    <Check size={12} />
                    <span>Approve &amp; Execute</span>
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => handleReject(app.id)}>
                    <X size={12} />
                    <span>Reject</span>
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading AI Workspace..." />
      ) : (
        <div className="ds-ai-layout">
          <Card className="ds-ai-sidebar">
            <div className="ds-ai-search-wrap">
              <Search size={13} className="ds-ai-search-icon" aria-hidden="true" />
              <input
                type="text"
                className="ds-input ds-ai-search-input"
                placeholder="Search conversations..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                aria-label="Search conversations"
              />
              {searchQuery && (
                <button
                  type="button"
                  className="ds-ai-search-clear"
                  onClick={() => setSearchQuery('')}
                  aria-label="Clear search"
                >
                  <X size={12} />
                </button>
              )}
            </div>

            <div className="ds-ai-conv-list">
              {filteredConversations.length === 0 ? (
                <div className="ds-ai-empty">
                  <span className="ds-ai-empty__icon" aria-hidden="true">
                    <MessageSquare size={16} />
                  </span>
                  <span>
                    {searchQuery ? 'No matching chats.' : 'No conversations yet.'}
                  </span>
                </div>
              ) : (
                filteredConversations.map((c) => (
                  <div
                    key={c.id}
                    className={`ds-ai-conv-item ${activeConv?.id === c.id ? 'ds-ai-conv-item--active' : ''
                      }`}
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
                    <div className="ds-ai-conv-item__actions">
                      <button
                        type="button"
                        className="ds-ai-icon-btn"
                        onClick={() => {
                          setRenamingId(c.id);
                          setRenameText(c.title);
                        }}
                        title="Rename conversation"
                        aria-label={`Rename ${c.title}`}
                      >
                        <Pencil size={12} />
                      </button>
                      <button
                        type="button"
                        className="ds-ai-icon-btn is-danger"
                        onClick={() => setDeleteTarget(c)}
                        title="Delete conversation"
                        aria-label={`Delete ${c.title}`}
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>

          <div className="ds-ai-main">
            <Card>
              <div className="ds-ai-controls">
                <div className="ds-ai-controls__selectors">
                  <select
                    aria-label="Assistant Mode"
                    className="ds-input"
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                  >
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
                      const firstMod = models.find(
                        (m) => String(m.provider_id) === String(pid)
                      );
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

                  <select
                    aria-label="AI Model"
                    className="ds-input mono"
                    value={modelName}
                    onChange={(e) => setModelName(e.target.value)}
                  >
                    <option value="">Select Model</option>
                    {modelsForSelectedProvider.map((m) => (
                      <option key={`${m.provider_id}-${m.model_id}`} value={m.model_id}>
                        {m.model_id}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="ds-ai-controls__tools">
                  <div className="ds-ai-segmented" role="group" aria-label="Workspace drawers">
                    <button
                      type="button"
                      className={`ds-ai-seg-btn ${panelTab === 'context' ? 'is-active' : ''}`}
                      onClick={() =>
                        setPanelTab((p) => (p === 'context' ? 'none' : 'context'))
                      }
                    >
                      <FolderGit2 size={13} />
                      <span>Context{activeContextCount > 0 ? ` (${activeContextCount})` : ''}</span>
                    </button>
                    <button
                      type="button"
                      className={`ds-ai-seg-btn ${panelTab === 'tools' ? 'is-active' : ''}`}
                      onClick={() => setPanelTab((p) => (p === 'tools' ? 'none' : 'tools'))}
                    >
                      <Wrench size={13} />
                      <span>Tools</span>
                    </button>
                    <button
                      type="button"
                      className={`ds-ai-seg-btn ${panelTab === 'edit' ? 'is-active' : ''}`}
                      onClick={() => setPanelTab((p) => (p === 'edit' ? 'none' : 'edit'))}
                    >
                      <FileEdit size={13} />
                      <span>Propose Edit</span>
                    </button>
                  </div>

                  {activeConv?.id && (
                    <a
                      href={getConversationExportUrl(activeConv.id)}
                      download={`ai_conversation_${activeConv.id}.md`}
                      className="ds-btn ds-btn--ghost ds-btn--sm"
                    >
                      <Download size={13} />
                      <span>Export</span>
                    </a>
                  )}
                </div>
              </div>

              {panelTab === 'context' && (
                <div className="ds-ai-drawer">
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Project</span>
                      <select
                        className="ds-input"
                        value={projectId}
                        onChange={(e) => setProjectId(e.target.value)}
                      >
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
                      <select
                        className="ds-input"
                        value={contextScope}
                        onChange={(e) => setContextScope(e.target.value)}
                      >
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
                      <select
                        className="ds-input"
                        value={workspaceId}
                        onChange={(e) => setWorkspaceId(e.target.value)}
                      >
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
                      <textarea
                        className="ds-input mono"
                        rows={2}
                        value={selectedCode}
                        onChange={(e) => setSelectedCode(e.target.value)}
                      />
                    </label>
                    <label className="ds-field">
                      <span>Error / Stack Trace</span>
                      <textarea
                        className="ds-input mono"
                        rows={2}
                        value={errorText}
                        onChange={(e) => setErrorText(e.target.value)}
                      />
                    </label>
                  </div>
                  <div className="ds-ai-context-toggles">
                    {contextToggleItems.map((item) => (
                      <label
                        key={item.label}
                        className={`ds-ai-check-pill ${item.checked ? 'is-checked' : ''}`}
                      >
                        <input
                          type="checkbox"
                          checked={item.checked}
                          onChange={(e) => item.setter(e.target.checked)}
                        />
                        <span>{item.label}</span>
                      </label>
                    ))}
                    <Button variant="secondary" size="sm" onClick={handlePreviewContext}>
                      <Eye size={13} />
                      <span>Preview Sent Context</span>
                    </Button>
                  </div>
                </div>
              )}

              {panelTab === 'tools' && (
                <form className="ds-ai-drawer" onSubmit={handleRunTool}>
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Controlled DevStation Tool</span>
                      <select
                        className="ds-input"
                        value={selectedToolId}
                        onChange={(e) => setSelectedToolId(e.target.value)}
                      >
                        {tools.map((t) => (
                          <option key={t.tool_id} value={t.tool_id}>
                            {t.tool_id}{' '}
                            {t.requires_approval ? '(Approval Required)' : '(Read-only)'}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="ds-field">
                      <span>Arguments (JSON)</span>
                      <input
                        className="ds-input mono"
                        value={toolArgsText}
                        onChange={(e) => setToolArgsText(e.target.value)}
                      />
                    </label>
                  </div>
                  <div className="ds-ai-btn-row">
                    <Button type="submit" variant="primary" size="sm">
                      Run / Request Tool
                    </Button>
                  </div>
                  {toolResult && (
                    <pre className="ds-ai-approval-diff">
                      {JSON.stringify(toolResult, null, 2)}
                    </pre>
                  )}
                </form>
              )}

              {panelTab === 'edit' && (
                <form className="ds-ai-drawer" onSubmit={handleProposeEdit}>
                  <div className="ds-form-grid">
                    <label className="ds-field">
                      <span>Target Project</span>
                      <select
                        className="ds-input"
                        value={editProjectId || projectId}
                        onChange={(e) => setEditProjectId(e.target.value)}
                      >
                        <option value="">Select Project</option>
                        {(contextSources.projects || []).map((p) => (
                          <option key={p.id} value={String(p.id)}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="ds-field">
                      <span>Relative Path</span>
                      <input
                        className="ds-input mono"
                        value={editRelPath}
                        onChange={(e) => setEditRelPath(e.target.value)}
                        placeholder="src/example.py"
                        required
                      />
                    </label>
                  </div>
                  <label className="ds-field">
                    <span>Change Summary</span>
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
                      rows={4}
                      value={editNewContent}
                      onChange={(e) => setEditNewContent(e.target.value)}
                      required
                    />
                  </label>
                  <div className="ds-ai-btn-row">
                    <Button type="submit" variant="primary" size="sm">
                      Generate Diff Preview for Approval
                    </Button>
                  </div>
                </form>
              )}
            </Card>

            <Card title={activeConv?.title || 'Start a Conversation'}>
              <div className="ds-ai-messages">
                {(activeConv?.messages || []).length === 0 && !streamDraft ? (
                  <div className="ds-ai-empty">
                    <span className="ds-ai-empty__icon" aria-hidden="true">
                      <Bot size={20} />
                    </span>
                    <p>
                      Ask a question about your architecture, paste an error trace, or enable Git
                      diff / server logs in the <strong>Context</strong> drawer above.
                    </p>
                  </div>
                ) : (
                  (activeConv?.messages || []).map((msg) => (
                    <div key={msg.id} className={`ds-ai-msg ds-ai-msg--${msg.role}`}>
                      <div className="ds-ai-msg__head">
                        <div className="ds-ai-msg__meta">
                          <span className="ds-ai-msg__role-icon" aria-hidden="true">
                            {msg.role === 'user' ? <User size={12} /> : <Bot size={12} />}
                          </span>
                          <strong>
                            {msg.role === 'user' ? 'You' : msg.model_name || 'DevStation AI'}
                          </strong>
                          {msg.mode && <Badge variant="neutral">{msg.mode}</Badge>}
                          {msg.input_tokens != null && (
                            <span className="ds-ai-chip">
                              {msg.input_tokens} in / {msg.output_tokens} out
                              {msg.tokens_estimated ? ' est' : ''}
                            </span>
                          )}
                          {msg.latency_ms != null && (
                            <span className="ds-ai-chip">{msg.latency_ms}ms</span>
                          )}
                        </div>
                        {msg.role === 'assistant' && msg.content && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleCopyMessage(msg)}
                            title="Copy response"
                          >
                            {copiedMsgId === msg.id ? (
                              <Check size={12} />
                            ) : (
                              <Copy size={12} />
                            )}
                            <span>{copiedMsgId === msg.id ? 'Copied' : 'Copy'}</span>
                          </Button>
                        )}
                      </div>
                      {msg.error_message ? (
                        <div className="ds-ai-banner is-error">{msg.error_message}</div>
                      ) : (
                        <MarkdownMessage content={msg.content} />
                      )}
                      {msg.context_summary?.length > 0 && (
                        <div className="ds-ai-msg__ctx">
                          {msg.context_summary.map((ctx, i) => (
                            <span key={`${ctx.label}-${i}`} className="ds-ai-chip">
                              {ctx.label} ({ctx.char_count} chars)
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
                {streaming && (
                  <div className="ds-ai-msg ds-ai-msg--assistant">
                    <div className="ds-ai-msg__head">
                      <span className="ds-ai-msg__meta">
                        <span className="ds-ai-msg__role-icon" aria-hidden="true">
                          <Bot size={12} />
                        </span>
                        <strong>{modelName || 'Streaming...'}</strong>
                      </span>
                      <span className="ds-ai-chip is-info">
                        <span className="ds-ai-dot" aria-hidden="true" />
                        Streaming
                      </span>
                    </div>
                    <MarkdownMessage content={streamDraft || 'Thinking...'} />
                  </div>
                )}
              </div>

              <form
                className="ds-ai-composer"
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendPrompt();
                }}
              >
                <textarea
                  className="ds-input ds-ai-composer__textarea"
                  rows={3}
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  onKeyDown={(e) => {
                    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                      e.preventDefault();
                      handleSendPrompt();
                    }
                  }}
                  placeholder="Ask DevStation AI (suggestions never modify files without your approval)..."
                  disabled={streaming || (settings && !settings.enabled)}
                />
                <div className="ds-ai-composer__bar">
                  <div className="ds-ai-btn-row">
                    {lastUserMsg && !streaming ? (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => handleSendPrompt(lastUserMsg.content)}
                      >
                        <RotateCw size={12} />
                        <span>Regenerate / Retry</span>
                      </Button>
                    ) : (
                      <span className="ds-ai-composer__hint">
                        Press Ctrl+Enter to send · Suggestions require approval before editing files
                      </span>
                    )}
                  </div>
                  <div className="ds-ai-btn-row">
                    {streaming ? (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={handleStopStreaming}
                      >
                        <Square size={12} />
                        <span>Stop Generation</span>
                      </Button>
                    ) : (
                      <Button
                        type="submit"
                        variant="primary"
                        size="sm"
                        disabled={!promptInput.trim() || (settings && !settings.enabled)}
                      >
                        <Send size={13} />
                        <span>Send Prompt</span>
                      </Button>
                    )}
                  </div>
                </div>
              </form>
            </Card>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(previewModalData)}
        title="Context Transparency Preview"
        onClose={() => setPreviewModalData(null)}
        maxWidth={700}
      >
        {previewModalData && (
          <div className="ds-ai-modal-stack">
            {previewModalData.external_data_warning && (
              <div className="ds-ai-banner is-warn">
                <span className="ds-ai-banner__main">
                  <AlertTriangle size={14} />
                  <span>{previewModalData.external_data_warning}</span>
                </span>
              </div>
            )}
            <div className="ds-ai-btn-row">
              <span className="ds-ai-chip">{previewModalData.total_chars} chars</span>
              <span
                className={`ds-ai-chip ${previewModalData.total_redactions > 0 ? 'is-ok' : ''
                  }`}
              >
                {previewModalData.total_redactions} secret(s) redacted
              </span>
            </div>
            {previewModalData.excluded_files?.length > 0 && (
              <div className="ds-ai-banner is-info">
                Excluded: {previewModalData.excluded_files.join(', ')}
              </div>
            )}
            <pre className="ds-ai-approval-diff is-tall">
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
