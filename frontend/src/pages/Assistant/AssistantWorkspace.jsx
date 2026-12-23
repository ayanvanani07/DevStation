import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  Download,
  GitBranch,
  Info,
  MessageSquare,
  PanelLeft,
  PanelRight,
  Pencil,
  Pin,
  Plus,
  RotateCw,
  Search,
  ShieldAlert,
  Sparkles,
  Trash2,
  User,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import {
  approveAIAction,
  branchAIConversation,
  cancelAIStream,
  createAIConversation,
  deleteAIConversation,
  executeAITool,
  fetchAIApprovals,
  fetchAIConversation,
  fetchAIConversations,
  fetchAIFileSnapshots,
  fetchAIModels,
  fetchAIModes,
  fetchAIProviders,
  fetchAISettings,
  fetchAITools,
  fetchContextSources,
  fetchProjectIndexStats,
  getConversationExportUrl,
  indexProjectContext,
  normalizeApiError,
  previewAIContext,
  proposeAIFileEdit,
  regenerateAIMessage,
  rejectAIAction,
  sendAIMessage,
  streamAIMessage,
  undoAIFileSnapshot,
  updateAIConversation,
} from '../../services/aiService';
import { createSnippet } from '../../services/documentationService';
import { executeTerminalCommand, fetchTerminalSessions } from '../../services/terminalServerService';
import { AssistantNav } from './AssistantNav';
import { ChatInspector } from './components/ChatInspector';
import { ContextMentionInput } from './components/ContextMentionInput';
import { DiffPreview } from './components/DiffPreview';
import { ToolCallCard } from './components/ToolCallCard';
import { MarkdownMessage } from './MarkdownMessage';
import './Assistant.css';

const STARTER_PROMPTS = [
  { label: 'Explain repo architecture', prompt: 'Summarize the architecture and key modules of the selected project.', mode: 'architecture' },
  { label: 'Debug recent errors', prompt: 'Analyze the attached error trace or server logs and pinpoint likely root causes.', mode: 'debug' },
  { label: 'Review unstaged changes', prompt: 'Review the current Git diff for bugs, edge cases, and security concerns.', mode: 'review' },
  { label: 'Generate focused tests', prompt: 'Suggest targeted unit/integration tests for the current component or endpoint.', mode: 'testing' },
];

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
  const [snapshots, setSnapshots] = useState([]);
  const [indexStats, setIndexStats] = useState(null);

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

  const [railOpen, setRailOpen] = useState(true);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [inspectorTab, setInspectorTab] = useState('context');
  const [streaming, setStreaming] = useState(false);
  const [streamDraft, setStreamDraft] = useState('');
  const abortControllerRef = useRef(null);
  const copyTimerRef = useRef(null);
  const composerRef = useRef(null);
  const [copiedMsgId, setCopiedMsgId] = useState(null);
  const [busyAction, setBusyAction] = useState(false);
  const [selectedHunksByApproval, setSelectedHunksByApproval] = useState({});

  const [previewModalData, setPreviewModalData] = useState(null);
  const [toolResult, setToolResult] = useState(null);
  const [selectedToolId, setSelectedToolId] = useState('projects.list');
  const [toolArgsText, setToolArgsText] = useState('{}');

  const [editProjectId, setEditProjectId] = useState('');
  const [editRelPath, setEditRelPath] = useState('');
  const [editNewContent, setEditNewContent] = useState('');
  const [editSummary, setEditSummary] = useState('Apply proposed code update');

  const [terminalConfirm, setTerminalConfirm] = useState(null);
  const [renamingId, setRenamingId] = useState(null);
  const [renameText, setRenameText] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [showJumpLatest, setShowJumpLatest] = useState(false);
  const messagesListRef = useRef(null);
  const stickToBottomRef = useRef(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
      if (abortControllerRef.current) abortControllerRef.current.abort();
    };
  }, []);

  useLiveEvents(
    useCallback((evt) => {
      const evtType = String(evt?.type || '');
      if (evtType.startsWith('ai.approval.') || evtType.startsWith('ai.task.')) {
        fetchAIApprovals('pending')
          .then((list) => setApprovals(list || []))
          .catch(() => {});
      }
    }, [])
  );

  const hydrateConversationControls = useCallback((detail) => {
    if (!detail) return;
    const cfg = detail.context_config || {};
    setMode(detail.mode || 'general');
    if (detail.provider_id) setProviderId(String(detail.provider_id));
    if (detail.model_name) setModelName(detail.model_name);
    setProjectId(detail.project_id ? String(detail.project_id) : (cfg.project_ids?.[0] ? String(cfg.project_ids[0]) : ''));
    setWorkspaceId(detail.workspace_id ? String(detail.workspace_id) : (cfg.workspace_id ? String(cfg.workspace_id) : ''));
    setContextScope(detail.context_scope || 'project');
    setFilePathsText(Array.isArray(cfg.file_paths) ? cfg.file_paths.join(', ') : '');
    setSelectedCode(cfg.selected_code || '');
    setErrorText(cfg.error_text || '');
    setIncludeGitDiff(Boolean(cfg.include_git_diff));
    setIncludeTerminal(Boolean(cfg.include_terminal_output));
    setIncludeServerLogs(Boolean(cfg.include_server_logs));
    setIncludeTests(Boolean(cfg.include_test_results));
    setIncludeDocs(Boolean(cfg.include_docs));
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
      Promise.resolve(fetchAIFileSnapshots?.()).catch(() => []),
    ])
      .then(async ([sett, provs, mods, mds, convs, ctxSrc, tls, appr, snaps]) => {
        if (!active) return;
        setSettings(sett);
        setProviders(provs || []);
        setModels(mods || []);
        setModes(mds || []);
        setConversations(convs || []);
        setContextSources(ctxSrc || { projects: [], workspaces: [] });
        setTools(tls || []);
        setApprovals(appr || []);
        setSnapshots(snaps || []);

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
            hydrateConversationControls(detail);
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
  }, [routeConvId, hydrateConversationControls]);

  useEffect(() => {
    if (!projectId) {
      return undefined;
    }
    let active = true;
    Promise.resolve(fetchProjectIndexStats?.(Number(projectId)))
      .then((st) => {
        if (active && st) setIndexStats(st);
      })
      .catch(() => {
        if (active) setIndexStats(null);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const effectiveIndexStats =
    projectId && indexStats?.project_id === Number(projectId) ? indexStats : null;

  useEffect(() => {
    const el = messagesListRef.current;
    if (!el || !stickToBottomRef.current) return;
    el.scrollTop = el.scrollHeight;
  }, [activeConv?.messages?.length, streamDraft]);

  function handleMessagesScroll() {
    const el = messagesListRef.current;
    if (!el) return;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distance < 48;
    stickToBottomRef.current = nearBottom;
    setShowJumpLatest(!nearBottom);
  }

  function jumpToLatest() {
    const el = messagesListRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    stickToBottomRef.current = true;
    setShowJumpLatest(false);
  }

  const handleNewConversation = useCallback(async () => {
    setError(null);
    setNotice(null);
    try {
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
      composerRef.current?.focus();
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }, [mode, providerId, modelName, projectId, workspaceId, contextScope, buildContextConfigObj, navigate]);

  useEffect(() => {
    function onGlobalKeyDown(e) {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey) {
        const k = e.key.toLowerCase();
        if (k === 'n') {
          e.preventDefault();
          handleNewConversation();
        } else if (k === 'i') {
          e.preventDefault();
          setInspectorOpen((v) => !v);
        } else if (k === 'b') {
          e.preventDefault();
          setRailOpen((v) => !v);
        }
      }
    }
    window.addEventListener('keydown', onGlobalKeyDown);
    return () => window.removeEventListener('keydown', onGlobalKeyDown);
  }, [handleNewConversation]);

  const filteredConversations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = q
      ? conversations.filter((c) => c.title.toLowerCase().includes(q))
      : conversations;
    return [...list].sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));
  }, [conversations, searchQuery]);

  const modelsForSelectedProvider = useMemo(() => {
    if (!providerId) return models;
    return models.filter((m) => String(m.provider_id) === String(providerId));
  }, [models, providerId]);

  const attachedFilesList = useMemo(
    () =>
      filePathsText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    [filePathsText]
  );

  async function selectConversation(convId) {
    setError(null);
    setNotice(null);
    try {
      const detail = await fetchAIConversation(convId);
      setActiveConv(detail);
      hydrateConversationControls(detail);
      navigate(`/assistant/chat/${convId}`);
      stickToBottomRef.current = true;
    } catch (err) {
      setError(normalizeApiError(err));
    }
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

  async function handleRegenerateMessage(targetMsgId = null) {
    if (!activeConv?.id) return;
    const msgs = activeConv.messages || [];
    const lastMsg = targetMsgId ? msgs.find((m) => m.id === targetMsgId) : msgs[msgs.length - 1];
    if (!lastMsg) return;

    setError(null);
    setNotice(null);
    setBusyAction(true);
    try {
      await regenerateAIMessage(activeConv.id, lastMsg.id, {
        mode,
        provider_id: providerId ? Number(providerId) : null,
        model_name: modelName || null,
      });
      const refreshed = await fetchAIConversation(activeConv.id);
      setActiveConv(refreshed);
      setNotice('Regenerated response cleanly in-place.');
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyAction(false);
    }
  }

  async function handleBranchFromMessage(msgId) {
    if (!activeConv?.id) return;
    setError(null);
    try {
      const branched = await branchAIConversation(activeConv.id, msgId);
      setConversations((prev) => [branched, ...prev]);
      setActiveConv(branched);
      navigate(`/assistant/chat/${branched.id}`);
      setNotice(`Branched conversation into '${branched.title}'.`);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleStopStreaming() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (activeConv?.id) {
      await cancelAIStream(activeConv.id).catch(() => {});
      const refreshed = await fetchAIConversation(activeConv.id).catch(() => null);
      if (refreshed) setActiveConv(refreshed);
    }
    setStreamDraft('');
    setNotice('Generation stopped. Partial output was preserved.');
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

  async function handleIndexProject(pid) {
    setError(null);
    try {
      const res = await indexProjectContext(pid);
      setNotice(`Indexed ${res.files_indexed} files (${res.chunks_created} chunks) locally.`);
      const st = await fetchProjectIndexStats(pid);
      setIndexStats(st);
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
        setNotice(`Approval requested for tool '${selectedToolId}'. Review and approve above.`);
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
    const targetProjectId = editProjectId || projectId;
    if (!targetProjectId || Number(targetProjectId) <= 0) {
      setError('Select a registered project before proposing a file edit.');
      return;
    }
    try {
      const created = await proposeAIFileEdit({
        project_id: Number(targetProjectId),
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

  async function handleApprove(approvalId, selectedHunks = null) {
    setError(null);
    setBusyAction(true);
    try {
      const updated = Array.isArray(selectedHunks)
        ? await approveAIAction(approvalId, selectedHunks)
        : await approveAIAction(approvalId);
      setApprovals((prev) => prev.filter((a) => a.id !== approvalId));
      setNotice(`Executed approved action: ${updated.title}`);
      const snaps = await Promise.resolve(fetchAIFileSnapshots?.()).catch(() => null);
      if (snaps) setSnapshots(snaps);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyAction(false);
    }
  }

  async function handleReject(approvalId) {
    setError(null);
    setBusyAction(true);
    try {
      await rejectAIAction(approvalId);
      setApprovals((prev) => prev.filter((a) => a.id !== approvalId));
      setNotice('Pending AI action rejected.');
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyAction(false);
    }
  }

  async function handleUndoSnapshot(snapshotId) {
    setError(null);
    setBusyAction(true);
    try {
      const undone = await undoAIFileSnapshot(snapshotId);
      setSnapshots((prev) => prev.map((s) => (s.id === undone.id ? undone : s)));
      setNotice(`Reverted file '${undone.relative_path}' to snapshot state.`);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyAction(false);
    }
  }

  async function handleTogglePin(conv) {
    try {
      const updated = await updateAIConversation(conv.id, { pinned: !conv.pinned });
      setConversations((prev) => prev.map((c) => (c.id === conv.id ? updated : c)));
      if (activeConv?.id === conv.id) {
        setActiveConv((prev) => (prev ? { ...prev, pinned: updated.pinned } : prev));
      }
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleRenameSubmit(convId) {
    const clean = renameText.trim();
    setRenamingId(null);
    if (!clean) return;
    try {
      const updated = await updateAIConversation(convId, { title: clean });
      setConversations((prev) => prev.map((c) => (c.id === convId ? updated : c)));
      if (activeConv?.id === convId) {
        setActiveConv((prev) => ({ ...prev, title: clean }));
      }
    } catch (err) {
      setError(normalizeApiError(err));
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

  function handleAttachMentionFile(relPath) {
    const existing = attachedFilesList;
    if (!existing.includes(relPath)) {
      setFilePathsText([...existing, relPath].join(', '));
    }
  }

  function handleApplyCodeToFile(codeContent, lang) {
    setEditNewContent(codeContent);
    if (!editRelPath && attachedFilesList.length > 0) {
      setEditRelPath(attachedFilesList[0]);
    }
    setEditSummary(`Apply ${lang || 'code'} suggestion from AI response`);
    setInspectorTab('edit');
    setInspectorOpen(true);
  }

  async function handleSaveCodeSnippet(codeContent, lang) {
    try {
      await createSnippet({
        title: `AI Snippet (${lang || 'text'}) - ${new Date().toLocaleTimeString()}`,
        language: lang || 'plaintext',
        code_content: codeContent,
        tags: ['ai-assistant'],
        project_id: projectId ? Number(projectId) : null,
      });
      setNotice('Saved code block to DevStation Snippets.');
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function confirmExecuteTerminalSnippet() {
    if (!terminalConfirm) return;
    setError(null);
    try {
      const sessions = await fetchTerminalSessions(false);
      const activeSess = Array.isArray(sessions) && sessions.length > 0 ? sessions[0] : null;
      if (!activeSess) {
        navigate('/terminal');
        setNotice('No active terminal session open; opened Terminal Workspace cleanly.');
      } else {
        await executeTerminalCommand(activeSess.session_uid, terminalConfirm.code.trim(), true);
        setNotice(`Sent confirmed command to terminal session '${activeSess.title || activeSess.shell_type}'.`);
      }
      setTerminalConfirm(null);
    } catch (err) {
      setError(normalizeApiError(err));
      setTerminalConfirm(null);
    }
  }

  const lastUserMsg = useMemo(() => {
    const msgs = activeConv?.messages || [];
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      if (msgs[i].role === 'user') return msgs[i];
    }
    return null;
  }, [activeConv]);

  const lastAssistantMsg = useMemo(() => {
    const msgs = activeConv?.messages || [];
    for (let i = msgs.length - 1; i >= 0; i -= 1) {
      if (msgs[i].role === 'assistant') return msgs[i];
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

  function openInspector(tabName) {
    setInspectorTab(tabName);
    setInspectorOpen(true);
  }

  function toggleHunkForApproval(appId, hunkIdx, totalHunks) {
    setSelectedHunksByApproval((prev) => {
      const current = prev[appId] ?? Array.from({ length: totalHunks }, (_, i) => i);
      const exists = current.includes(hunkIdx);
      const next = exists ? current.filter((h) => h !== hunkIdx) : [...current, hunkIdx].sort((a, b) => a - b);
      return { ...prev, [appId]: next };
    });
  }

  return (
    <div className="ds-ai-page is-workspace">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Developer Assistant</h1>
          <p className="ds-page-subtitle">
            Local-first coding workbench &amp; controlled agent across Ollama, LM Studio, llama.cpp,
            and optional APIs.
          </p>
        </div>
        <div className="ds-ai-header-actions">
          <Button variant="primary" size="sm" onClick={handleNewConversation}>
            <Plus size={14} />
            <span>New Chat</span>
          </Button>
        </div>
      </div>

      <AssistantNav
        settings={settings}
        activeModel={modelName}
        pendingApprovalsCount={approvals.length}
        onOpenApprovals={() => openInspector('approvals')}
      />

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

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading AI Workspace..." />
      ) : (
        <div
          className={`ds-ai-workbench ${!railOpen ? 'is-rail-collapsed' : ''} ${
            inspectorOpen ? 'has-inspector' : ''
          }`}
        >
          {/* Left Rail: Conversations */}
          <aside className="ds-ai-rail" aria-label="Conversations">
            <div className="ds-ai-rail__head">
              <div className="ds-ai-search">
                <Search size={13} className="ds-ai-search__icon" aria-hidden="true" />
                <input
                  className="ds-input ds-ai-search__input"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter chats..."
                  aria-label="Filter chats"
                />
              </div>
            </div>

            <div className="ds-ai-rail__list">
              {filteredConversations.length === 0 ? (
                <div className="ds-ai-empty">
                  <span className="ds-ai-empty__icon" aria-hidden="true">
                    <MessageSquare size={16} />
                  </span>
                  <p>No conversations yet.</p>
                </div>
              ) : (
                filteredConversations.map((c) => {
                  const isActive = activeConv?.id === c.id;
                  return (
                    <div
                      key={c.id}
                      className={`ds-ai-conv-item ${isActive ? 'is-active' : ''}`}
                    >
                      {renamingId === c.id ? (
                        <input
                          className="ds-input"
                          value={renameText}
                          onChange={(e) => setRenameText(e.target.value)}
                          onBlur={() => handleRenameSubmit(c.id)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') handleRenameSubmit(c.id);
                            if (e.key === 'Escape') setRenamingId(null);
                          }}
                          autoFocus
                        />
                      ) : (
                        <>
                          <button
                            type="button"
                            className="ds-ai-conv-item__btn"
                            onClick={() => selectConversation(c.id)}
                          >
                            <span className="ds-ai-conv-item__title">
                              {c.pinned && <Pin size={10} aria-hidden="true" />}
                              <span>{c.title}</span>
                            </span>
                            <span className="ds-ai-conv-item__meta">
                              {c.mode} · {c.message_count} msgs
                            </span>
                          </button>
                          <div className="ds-ai-conv-item__actions">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => handleTogglePin(c)}
                              title={c.pinned ? 'Unpin' : 'Pin conversation'}
                              aria-label={c.pinned ? 'Unpin conversation' : 'Pin conversation'}
                            >
                              <Pin size={11} />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setRenamingId(c.id);
                                setRenameText(c.title);
                              }}
                              title="Rename"
                              aria-label={`Rename ${c.title}`}
                            >
                              <Pencil size={11} />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              className="ds-ai-icon-btn is-danger"
                              onClick={() => setDeleteTarget(c)}
                              title="Delete"
                              aria-label={`Delete ${c.title}`}
                            >
                              <Trash2 size={11} />
                            </Button>
                          </div>
                        </>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </aside>

          {/* Center Stage */}
          <div className="ds-ai-stage">
            <div className="ds-ai-stage__topbar">
              <div className="ds-ai-stage__title-group">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setRailOpen((v) => !v)}
                  title="Toggle conversation rail (Ctrl+Shift+B)"
                  aria-label="Toggle conversation rail"
                >
                  <PanelLeft size={14} />
                </Button>
                <span className="ds-ai-stage__title">
                  {activeConv?.title || 'Start a Conversation'}
                </span>
                {activeConv?.branch_from_message_id && (
                  <span className="ds-ai-chip is-info">Branched</span>
                )}
              </div>

              <div className="ds-ai-stage__controls">
                <select
                  className="ds-ai-compact-select"
                  value={mode}
                  onChange={(e) => setMode(e.target.value)}
                  aria-label="Assistant mode"
                >
                  {modes.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                </select>
                <select
                  className="ds-ai-compact-select mono"
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value)}
                  aria-label="Model selector"
                >
                  <option value="">Auto model</option>
                  {modelsForSelectedProvider.map((m) => (
                    <option key={`${m.provider_id}-${m.model_id}`} value={m.model_id}>
                      {m.model_id}
                    </option>
                  ))}
                </select>
                <select
                  className="ds-ai-compact-select"
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  aria-label="Project scope"
                >
                  <option value="">No project</option>
                  {(contextSources.projects || []).map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name}
                    </option>
                  ))}
                </select>
                {activeConv && (
                  <a
                    href={getConversationExportUrl(activeConv.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="ds-btn ds-btn--ghost ds-btn--sm"
                    title="Export Markdown"
                  >
                    <Download size={13} />
                  </a>
                )}
                <Button
                  variant={inspectorOpen ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => setInspectorOpen((v) => !v)}
                  title="Toggle Inspector Drawer (Ctrl+Shift+I)"
                >
                  <PanelRight size={13} />
                  <span>Inspector</span>
                </Button>
              </div>
            </div>

            <div
              className="ds-ai-messages"
              ref={messagesListRef}
              onScroll={handleMessagesScroll}
            >
              <div className="ds-ai-thread-wrap">
                {approvals.length > 0 && (
                  <div className="ds-ai-approval-stack" role="region" aria-label="Pending AI Approvals">
                    {approvals.map((app) => {
                      const hunkMatches = app.diff_preview ? (app.diff_preview.match(/^@@/gm) || []).length : 0;
                      const selHunks = selectedHunksByApproval[app.id] || null;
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
                              selectedHunks={selHunks}
                              onToggleHunk={(idx) => toggleHunkForApproval(app.id, idx, hunkMatches)}
                            />
                          )}
                          <div className="ds-ai-btn-row">
                            <Button
                              variant="primary"
                              size="sm"
                              disabled={busyAction}
                              onClick={() => handleApprove(app.id, selHunks)}
                            >
                              <Check size={12} />
                              <span>Approve &amp; Execute</span>
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyAction}
                              onClick={() => handleReject(app.id)}
                            >
                              <X size={12} />
                              <span>Reject</span>
                            </Button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {(activeConv?.messages || []).length === 0 && !streamDraft ? (
                  <div className="ds-ai-empty">
                    <span className="ds-ai-empty__icon" aria-hidden="true">
                      <Sparkles size={18} />
                    </span>
                    <p>
                      Local-first developer workbench. Type <code>@</code> to attach files,{' '}
                      <code>/</code> for mode commands, or start from a prompt below.
                    </p>
                    <div className="ds-ai-btn-row">
                      {STARTER_PROMPTS.map((sp) => (
                        <Button
                          key={sp.label}
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            setMode(sp.mode);
                            setPromptInput(sp.prompt);
                            composerRef.current?.focus();
                          }}
                        >
                          {sp.label}
                        </Button>
                      ))}
                    </div>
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
                            <span className="ds-ai-chip mono">
                              {msg.input_tokens} in / {msg.output_tokens} out
                              {msg.tokens_estimated ? ' est' : ''}
                            </span>
                          )}
                          {msg.estimated_cost_usd != null && (
                            <span className="ds-ai-chip mono">
                              ${Number(msg.estimated_cost_usd).toFixed(4)}
                            </span>
                          )}
                          {msg.latency_ms != null && (
                            <span className="ds-ai-chip mono">{msg.latency_ms}ms</span>
                          )}
                        </div>
                        <div className="ds-ai-btn-row">
                          {msg.role === 'assistant' && msg.content && (
                            <>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleRegenerateMessage(msg.id)}
                                title="Regenerate response in-place"
                                disabled={streaming || busyAction}
                              >
                                <RotateCw size={12} />
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleBranchFromMessage(msg.id)}
                                title="Branch conversation from here"
                                disabled={streaming}
                              >
                                <GitBranch size={12} />
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleCopyMessage(msg)}
                                title="Copy response"
                              >
                                {copiedMsgId === msg.id ? <Check size={12} /> : <Copy size={12} />}
                                <span>{copiedMsgId === msg.id ? 'Copied' : 'Copy'}</span>
                              </Button>
                            </>
                          )}
                        </div>
                      </div>

                      {msg.tool_calls?.length > 0 && (
                        <div className="ds-ai-form-stack">
                          {msg.tool_calls.map((tc, i) => (
                            <ToolCallCard
                              key={`${tc.tool_id}-${i}`}
                              call={tc}
                              onApprove={handleApprove}
                              onReject={handleReject}
                              busy={busyAction}
                            />
                          ))}
                        </div>
                      )}

                      {msg.error_message ? (
                        <div className="ds-ai-banner is-error">{msg.error_message}</div>
                      ) : (
                        <MarkdownMessage
                          content={msg.content}
                          reasoning={msg.reasoning_content}
                          onApplyCode={handleApplyCodeToFile}
                          onRunInTerminal={(code) => setTerminalConfirm({ code })}
                          onSaveSnippet={handleSaveCodeSnippet}
                        />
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
                    <MarkdownMessage
                      content={streamDraft || 'Thinking...'}
                      streaming
                    />
                  </div>
                )}
              </div>
            </div>

            {showJumpLatest && (
              <div className="ds-ai-jump-wrap">
                <Button type="button" variant="secondary" size="sm" onClick={jumpToLatest}>
                  Jump to latest
                </Button>
              </div>
            )}

            <div className="ds-ai-composer-dock">
              <ContextMentionInput
                textareaRef={composerRef}
                value={promptInput}
                onChange={setPromptInput}
                onSubmit={() => handleSendPrompt()}
                onStopStreaming={handleStopStreaming}
                onRegenerate={() =>
                  lastAssistantMsg
                    ? handleRegenerateMessage(lastAssistantMsg.id)
                    : lastUserMsg && handleSendPrompt(lastUserMsg.content)
                }
                canRegenerate={Boolean(lastAssistantMsg || lastUserMsg)}
                streaming={streaming}
                disabled={Boolean(settings && !settings.enabled)}
                projectId={projectId}
                attachedFiles={attachedFilesList}
                onAttachFile={handleAttachMentionFile}
                onSelectMode={setMode}
                onOpenInspectorTab={(t) => openInspector(t)}
                lastUserPrompt={lastUserMsg?.content || ''}
              />
            </div>
          </div>

          <ChatInspector
            open={inspectorOpen}
            tab={inspectorTab}
            onTabChange={setInspectorTab}
            onClose={() => setInspectorOpen(false)}
            mode={mode}
            setMode={setMode}
            modes={modes}
            providerId={providerId}
            setProviderId={setProviderId}
            providers={providers}
            modelName={modelName}
            setModelName={setModelName}
            modelsForSelectedProvider={modelsForSelectedProvider}
            projectId={projectId}
            setProjectId={setProjectId}
            workspaceId={workspaceId}
            setWorkspaceId={setWorkspaceId}
            contextSources={contextSources}
            contextScope={contextScope}
            setContextScope={setContextScope}
            filePathsText={filePathsText}
            setFilePathsText={setFilePathsText}
            selectedCode={selectedCode}
            setSelectedCode={setSelectedCode}
            errorText={errorText}
            setErrorText={setErrorText}
            contextToggleItems={contextToggleItems}
            onPreviewContext={handlePreviewContext}
            onIndexProject={handleIndexProject}
            indexStats={effectiveIndexStats}
            tools={tools}
            selectedToolId={selectedToolId}
            setSelectedToolId={setSelectedToolId}
            toolArgsText={toolArgsText}
            setToolArgsText={setToolArgsText}
            onRunTool={handleRunTool}
            toolResult={toolResult}
            editProjectId={editProjectId}
            setEditProjectId={setEditProjectId}
            editRelPath={editRelPath}
            setEditRelPath={setEditRelPath}
            editSummary={editSummary}
            setEditSummary={setEditSummary}
            editNewContent={editNewContent}
            setEditNewContent={setEditNewContent}
            onProposeEdit={handleProposeEdit}
            approvals={approvals}
            onApprove={handleApprove}
            onReject={handleReject}
            snapshots={snapshots}
            onUndoSnapshot={handleUndoSnapshot}
            busyAction={busyAction}
          />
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
              <span className={`ds-ai-chip ${previewModalData.total_redactions > 0 ? 'is-ok' : ''}`}>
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
        open={Boolean(terminalConfirm)}
        title="Execute Command in Terminal?"
        message="Send this shell snippet to your active DevStation terminal session? Review carefully before running."
        detail={terminalConfirm?.code || ''}
        confirmLabel="Run in Terminal"
        onCancel={() => setTerminalConfirm(null)}
        onConfirm={confirmExecuteTerminalSnippet}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Conversation?"
        message={`Delete conversation "${deleteTarget?.title || ''}"? All messages in this conversation will be permanently removed.`}
        confirmLabel="Delete"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          const deletedId = deleteTarget.id;
          try {
            await deleteAIConversation(deletedId);
            setConversations((prev) => prev.filter((c) => c.id !== deletedId));
            if (activeConv?.id === deletedId) {
              setActiveConv(null);
              navigate('/assistant');
            }
            setDeleteTarget(null);
          } catch (err) {
            setError(normalizeApiError(err));
          }
        }}
      />
    </div>
  );
}
