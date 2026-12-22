import {
  ArrowLeft,
  ArrowRight,
  Columns,
  History,
  Layers,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Rows,
  Settings,
  Terminal as TerminalIcon,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { normalizeApiError } from '../../services/apiClient';
import { fetchProjects } from '../../services/projectService';
import {
  clearCommandHistory,
  closeTerminalSession,
  createCommandPreset,
  createTerminalProfile,
  createTerminalSession,
  deleteTerminalProfile,
  executeTerminalCommand,
  fetchCommandHistory,
  fetchTerminalWorkspace,
  reorderTerminalLayout,
  updateTerminalSession,
} from '../../services/terminalServerService';
import { TerminalProfileModal } from './TerminalProfileModal';
import { TerminalXtermPanel } from './TerminalXtermPanel';
import './Terminal.css';

export function TerminalWorkspacePage() {
  const { sessionId: routeSessionUid } = useParams();
  const [searchParams] = useSearchParams();
  const initialProjectId = searchParams.get('projectId') ? Number(searchParams.get('projectId')) : '';

  const [shells, setShells] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [profiles, setProfiles] = useState([]);
  const [presets, setPresets] = useState([]);
  const [projects, setProjects] = useState([]);
  const [history, setHistory] = useState([]);
  const [limitations, setLimitations] = useState([]);

  const [activeUid, setActiveUid] = useState(routeSessionUid || null);
  const [secondaryUid, setSecondaryUid] = useState(null);
  const [layoutMode, setLayoutMode] = useState('single'); // single | horizontal | vertical
  const [splitPercent, setSplitPercent] = useState(50);

  const [selectedShell, setSelectedShell] = useState('powershell');
  const [selectedProjectId, setSelectedProjectId] = useState(initialProjectId ? String(initialProjectId) : '');
  const [selectedProfileId, setSelectedProfileId] = useState('');
  const [selectedWslDistro, setSelectedWslDistro] = useState('');

  const [sidePanel, setSidePanel] = useState('presets'); // presets | history | none
  const [presetTechFilter, setPresetTechFilter] = useState('all');
  const [historySearch, setHistorySearch] = useState('');
  const [newPresetName, setNewPresetName] = useState('');
  const [newPresetCmd, setNewPresetCmd] = useState('');

  const [renamingUid, setRenamingUid] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [profileModalOpen, setProfileModalOpen] = useState(false);
  const [confirmClearHistory, setConfirmClearHistory] = useState(false);
  const [confirmCloseSession, setConfirmCloseSession] = useState(null);

  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [wsData, histData, projData] = await Promise.all([
        fetchTerminalWorkspace(),
        fetchCommandHistory({ limit: 80 }),
        fetchProjects().catch(() => ({ projects: [] })),
      ]);
      setShells(wsData.shells || []);
      setSessions(wsData.sessions || []);
      setProfiles(wsData.profiles || []);
      setPresets(wsData.presets || []);
      setLimitations(wsData.limitations || []);
      setHistory(histData || []);
      setProjects(Array.isArray(projData) ? projData : projData.projects || []);
      if (wsData.default_shell) {
        setSelectedShell((prev) => prev || wsData.default_shell);
      }
      if ((wsData.sessions || []).length > 0) {
        setActiveUid((prev) => {
          if (routeSessionUid && wsData.sessions.some((s) => s.session_uid === routeSessionUid)) {
            return routeSessionUid;
          }
          if (prev && wsData.sessions.some((s) => s.session_uid === prev)) {
            return prev;
          }
          return wsData.sessions[0].session_uid;
        });
      }
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setLoading(false);
    }
  }, [routeSessionUid]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchTerminalWorkspace(),
      fetchCommandHistory({ limit: 80 }),
      fetchProjects().catch(() => ({ projects: [] })),
    ])
      .then(([wsData, histData, projData]) => {
        if (!active) return;
        setShells(wsData.shells || []);
        setSessions(wsData.sessions || []);
        setProfiles(wsData.profiles || []);
        setPresets(wsData.presets || []);
        setLimitations(wsData.limitations || []);
        setHistory(histData || []);
        setProjects(Array.isArray(projData) ? projData : projData.projects || []);
        if (wsData.default_shell) setSelectedShell(wsData.default_shell);
        if ((wsData.sessions || []).length > 0) {
          setActiveUid(
            routeSessionUid && wsData.sessions.some((s) => s.session_uid === routeSessionUid)
              ? routeSessionUid
              : wsData.sessions[0].session_uid
          );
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
  }, [routeSessionUid]);

  const activeSession = useMemo(
    () => sessions.find((s) => s.session_uid === activeUid) || sessions[0] || null,
    [sessions, activeUid]
  );

  const secondarySession = useMemo(
    () =>
      layoutMode === 'single'
        ? null
        : sessions.find((s) => s.session_uid === secondaryUid && s.session_uid !== activeSession?.session_uid) ||
          sessions.find((s) => s.session_uid !== activeSession?.session_uid) ||
          null,
    [layoutMode, sessions, secondaryUid, activeSession]
  );

  const selectedShellObj = useMemo(
    () => shells.find((s) => s.shell_type === selectedShell) || null,
    [shells, selectedShell]
  );

  async function handleNewSession(e) {
    if (e) e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const created = await createTerminalSession({
        shell_type: selectedShell,
        project_id: selectedProjectId ? Number(selectedProjectId) : null,
        profile_id: selectedProfileId ? Number(selectedProfileId) : null,
        wsl_distribution: selectedShell === 'wsl' ? selectedWslDistro || null : null,
        sort_order: sessions.length,
        execute_profile_startup: Boolean(selectedProfileId),
      });
      setSessions((prev) => [...prev, created]);
      setActiveUid(created.session_uid);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setCreating(false);
    }
  }

  async function handleCloseConfirmed() {
    if (!confirmCloseSession) return;
    const targetUid = confirmCloseSession.session_uid;
    setConfirmCloseSession(null);
    try {
      await closeTerminalSession(targetUid);
      setSessions((prev) => {
        const remaining = prev.filter((s) => s.session_uid !== targetUid);
        if (activeUid === targetUid) {
          setActiveUid(remaining[0]?.session_uid || null);
        }
        if (secondaryUid === targetUid) {
          setSecondaryUid(null);
        }
        return remaining;
      });
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleRenameSubmit(sessionUid) {
    const clean = renameValue.trim();
    setRenamingUid(null);
    if (!clean) return;
    try {
      const updated = await updateTerminalSession(sessionUid, { name: clean });
      setSessions((prev) => prev.map((s) => (s.session_uid === sessionUid ? updated : s)));
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleMoveTab(sessionUid, direction) {
    const idx = sessions.findIndex((s) => s.session_uid === sessionUid);
    const nextIdx = idx + direction;
    if (idx < 0 || nextIdx < 0 || nextIdx >= sessions.length) return;
    const reordered = [...sessions];
    const [moved] = reordered.splice(idx, 1);
    reordered.splice(nextIdx, 0, moved);
    const normalized = reordered.map((item, i) => ({ ...item, sort_order: i }));
    setSessions(normalized);
    await reorderTerminalLayout(
      normalized.map((item) => ({
        session_uid: item.session_uid,
        sort_order: item.sort_order,
        split_group: item.split_group || null,
      }))
    ).catch(() => {});
  }

  async function handleRunPresetOrHistory(commandText) {
    if (!activeSession || !activeSession.live) {
      setError('Start or select a live terminal session before running a preset or historical command.');
      return;
    }
    try {
      const entry = await executeTerminalCommand(activeSession.session_uid, commandText, true);
      setHistory((prev) => [entry, ...prev]);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleAddPreset(e) {
    e.preventDefault();
    if (!newPresetName.trim() || !newPresetCmd.trim()) return;
    try {
      const created = await createCommandPreset({
        name: newPresetName.trim(),
        command: newPresetCmd.trim(),
        technology: presetTechFilter === 'all' ? 'any' : presetTechFilter,
      });
      setPresets((prev) => [...prev, created]);
      setNewPresetName('');
      setNewPresetCmd('');
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  const filteredPresets = useMemo(
    () =>
      presets.filter(
        (p) => presetTechFilter === 'all' || p.technology === presetTechFilter || p.technology === 'any'
      ),
    [presets, presetTechFilter]
  );

  const filteredHistory = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    if (!q) return history;
    return history.filter(
      (h) =>
        h.command_redacted.toLowerCase().includes(q) ||
        h.working_directory.toLowerCase().includes(q)
    );
  }, [history, historySearch]);

  return (
    <div className="ds-terminal-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Terminal Workspace</h1>
          <p className="ds-page-subtitle">
            Interactive ConPTY sessions across Windows PowerShell, PowerShell 7, CMD, Git Bash, and WSL.
          </p>
        </div>
        <div className="ds-terminal-header-actions">
          <Button variant="secondary" size="sm" onClick={() => setProfileModalOpen(true)}>
            <Settings size={14} /> Profiles
          </Button>
          <Button variant="secondary" size="sm" onClick={loadWorkspace} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'ds-spin' : ''} /> Refresh
          </Button>
        </div>
      </div>

      {error && <div className="ds-banner ds-banner--error">{error}</div>}

      <Card className="ds-terminal-launcher">
        <form className="ds-terminal-launcher__row" onSubmit={handleNewSession}>
          <select
            aria-label="Shell"
            className="ds-input"
            value={selectedShell}
            onChange={(e) => setSelectedShell(e.target.value)}
          >
            {shells.map((sh) => (
              <option key={sh.shell_type} value={sh.shell_type} disabled={!sh.available}>
                {sh.display_name} {sh.version ? `(${sh.version.slice(0, 18)})` : ''} {!sh.available ? '— Unavailable' : ''}
              </option>
            ))}
          </select>

          {selectedShell === 'wsl' && selectedShellObj?.distributions?.length > 0 && (
            <select
              aria-label="WSL Distribution"
              className="ds-input"
              value={selectedWslDistro || selectedShellObj.default_distribution || ''}
              onChange={(e) => setSelectedWslDistro(e.target.value)}
            >
              {selectedShellObj.distributions.map((dist) => (
                <option key={dist} value={dist}>
                  WSL: {dist}
                </option>
              ))}
            </select>
          )}

          <select
            aria-label="Project Working Directory"
            className="ds-input"
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
          >
            <option value="">Default Directory (Home)</option>
            {projects.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.name} ({p.primary_technology || 'project'})
              </option>
            ))}
          </select>

          <select
            aria-label="Terminal Profile"
            className="ds-input"
            value={selectedProfileId}
            onChange={(e) => setSelectedProfileId(e.target.value)}
          >
            <option value="">No Profile</option>
            {profiles.map((p) => (
              <option key={p.id} value={String(p.id)}>
                Profile: {p.name}
              </option>
            ))}
          </select>

          <Button type="submit" variant="primary" size="sm" disabled={creating}>
            <Plus size={14} /> {creating ? 'Starting...' : 'New Terminal'}
          </Button>
        </form>

        <div className="ds-terminal-toolbar">
          <div className="ds-terminal-shells">
            {shells.map((sh) => (
              <Badge key={sh.shell_type} variant={sh.available ? 'success' : 'neutral'}>
                {sh.shell_type}: {sh.available ? 'Ready' : 'Missing'}
              </Badge>
            ))}
          </div>
          <div className="ds-terminal-layout-controls">
            <div className="ds-terminal-segmented" role="group" aria-label="Split layout">
              <button
                type="button"
                className={`ds-terminal-seg-btn ${layoutMode === 'single' ? 'is-active' : ''}`}
                onClick={() => setLayoutMode('single')}
                title="Single Terminal Pane"
              >
                <TerminalIcon size={13} /> Single
              </button>
              <button
                type="button"
                className={`ds-terminal-seg-btn ${layoutMode === 'vertical' ? 'is-active' : ''}`}
                onClick={() => setLayoutMode('vertical')}
                disabled={sessions.length < 2}
                title="Side-by-side Split"
              >
                <Columns size={13} /> Split V
              </button>
              <button
                type="button"
                className={`ds-terminal-seg-btn ${layoutMode === 'horizontal' ? 'is-active' : ''}`}
                onClick={() => setLayoutMode('horizontal')}
                disabled={sessions.length < 2}
                title="Top-Bottom Split"
              >
                <Rows size={13} /> Split H
              </button>
            </div>

            {layoutMode !== 'single' && (
              <div className="ds-terminal-split-wrap">
                <input
                  aria-label="Split panel size"
                  type="range"
                  min={25}
                  max={75}
                  value={splitPercent}
                  onChange={(e) => setSplitPercent(Number(e.target.value))}
                  className="ds-terminal-split-range"
                />
                <span className="mono">{splitPercent}%</span>
              </div>
            )}

            <div className="ds-terminal-segmented" role="group" aria-label="Side drawer">
              <button
                type="button"
                className={`ds-terminal-seg-btn ${sidePanel === 'presets' ? 'is-active' : ''}`}
                onClick={() => setSidePanel((p) => (p === 'presets' ? 'none' : 'presets'))}
              >
                <Layers size={13} /> Presets
              </button>
              <button
                type="button"
                className={`ds-terminal-seg-btn ${sidePanel === 'history' ? 'is-active' : ''}`}
                onClick={() => setSidePanel((p) => (p === 'history' ? 'none' : 'history'))}
              >
                <History size={13} /> History
              </button>
            </div>
          </div>
        </div>
      </Card>

      {sessions.length > 0 && (
        <div className="ds-terminal-tabs" role="tablist">
          {sessions.map((s, idx) => (
            <div
              key={s.session_uid}
              className={`ds-terminal-tab ${activeSession?.session_uid === s.session_uid ? 'ds-terminal-tab--active' : ''}`}
            >
              {renamingUid === s.session_uid ? (
                <input
                  autoFocus
                  className="ds-input ds-terminal-tab__rename"
                  value={renameValue}
                  onChange={(e) => setRenameValue(e.target.value)}
                  onBlur={() => handleRenameSubmit(s.session_uid)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleRenameSubmit(s.session_uid);
                    if (e.key === 'Escape') setRenamingUid(null);
                  }}
                />
              ) : (
                <button
                  type="button"
                  className="ds-terminal-tab__select"
                  onClick={() => setActiveUid(s.session_uid)}
                >
                  <span className={`ds-dot ${s.live ? 'ds-dot--online' : ''}`} />
                  <span>{s.name}</span>
                  <span className="ds-terminal-tab__shell">{s.shell_type}</span>
                </button>
              )}
              <div className="ds-terminal-tab__btns">
                {idx > 0 && (
                  <button type="button" title="Move left" onClick={() => handleMoveTab(s.session_uid, -1)}>
                    <ArrowLeft size={11} />
                  </button>
                )}
                {idx < sessions.length - 1 && (
                  <button type="button" title="Move right" onClick={() => handleMoveTab(s.session_uid, 1)}>
                    <ArrowRight size={11} />
                  </button>
                )}
                <button
                  type="button"
                  title="Rename tab"
                  onClick={() => {
                    setRenamingUid(s.session_uid);
                    setRenameValue(s.name);
                  }}
                >
                  <Pencil size={11} />
                </button>
                <button
                  type="button"
                  title="Close terminal session"
                  onClick={() => setConfirmCloseSession(s)}
                >
                  <X size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {loading && sessions.length === 0 ? (
        <LoadingSkeleton variant="cards" count={3} label="Detecting Windows shells and loading terminal workspace..." />
      ) : (
        <div className={`ds-terminal-body ${sidePanel === 'none' ? 'is-no-drawer' : ''}`}>
          <div
            className={`ds-terminal-stage ds-terminal-stage--${layoutMode}`}
            style={
              layoutMode === 'vertical' && secondarySession
                ? { gridTemplateColumns: `${splitPercent}% ${100 - splitPercent}%` }
                : layoutMode === 'horizontal' && secondarySession
                  ? { gridTemplateRows: `${splitPercent}% ${100 - splitPercent}%` }
                  : undefined
            }
          >
            {activeSession ? (
              <>
                <TerminalXtermPanel
                  session={activeSession}
                  active
                  onSessionUpdate={(updated) =>
                    setSessions((prev) => prev.map((s) => (s.session_uid === updated.session_uid ? updated : s)))
                  }
                  onCommandRecorded={(entry) => setHistory((prev) => [entry, ...prev])}
                />
                {secondarySession && (
                  <TerminalXtermPanel
                    session={secondarySession}
                    active={false}
                    onFocusPane={(uid) => {
                      setSecondaryUid(activeSession.session_uid);
                      setActiveUid(uid);
                    }}
                    onSessionUpdate={(updated) =>
                      setSessions((prev) => prev.map((s) => (s.session_uid === updated.session_uid ? updated : s)))
                    }
                    onCommandRecorded={(entry) => setHistory((prev) => [entry, ...prev])}
                  />
                )}
              </>
            ) : (
              <Card className="ds-terminal-empty">
                <div className="ds-terminal-empty__icon">
                  <TerminalIcon size={24} />
                </div>
                <h3>No Active Terminal Sessions</h3>
                <p>
                  Choose an available Windows shell and optionally link a project directory above, then click{' '}
                  <strong>New Terminal</strong> to start an interactive session.
                </p>
                {limitations.length > 0 && (
                  <ul className="ds-terminal-notes">
                    {limitations.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                )}
              </Card>
            )}
          </div>

          {sidePanel !== 'none' && (
            <Card key={sidePanel} className="ds-terminal-sidebar ds-section-animate">
              {sidePanel === 'presets' ? (
                <div className="ds-terminal-drawer">
                  <div className="ds-terminal-drawer__head">
                    <h4>Command Presets</h4>
                    <select
                      className="ds-input"
                      style={{ width: 'auto', fontSize: 12 }}
                      value={presetTechFilter}
                      onChange={(e) => setPresetTechFilter(e.target.value)}
                    >
                      <option value="all">All Stacks</option>
                      <option value="nodejs">Node.js</option>
                      <option value="python">Python</option>
                      <option value="docker">Docker</option>
                      <option value="any">General / Git</option>
                    </select>
                  </div>
                  <div className="ds-terminal-drawer__list">
                    {filteredPresets.map((preset) => (
                      <div key={preset.id} className="ds-terminal-drawer__item">
                        <div className="ds-terminal-drawer__item-info">
                          <strong>{preset.name}</strong>
                          <code>{preset.command}</code>
                        </div>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={!activeSession?.live}
                          onClick={() => handleRunPresetOrHistory(preset.command)}
                        >
                          <Play size={12} /> Run
                        </Button>
                      </div>
                    ))}
                  </div>
                  <form className="ds-terminal-drawer__add" onSubmit={handleAddPreset}>
                    <input
                      className="ds-input"
                      placeholder="Preset name"
                      value={newPresetName}
                      onChange={(e) => setNewPresetName(e.target.value)}
                    />
                    <input
                      className="ds-input mono"
                      placeholder="Command (e.g. pytest -q)"
                      value={newPresetCmd}
                      onChange={(e) => setNewPresetCmd(e.target.value)}
                    />
                    <Button type="submit" variant="primary" size="sm" disabled={!newPresetName.trim() || !newPresetCmd.trim()}>
                      <Plus size={12} /> Save Preset
                    </Button>
                  </form>
                </div>
              ) : (
                <div className="ds-terminal-drawer">
                  <div className="ds-terminal-drawer__head">
                    <h4>Command History</h4>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={history.length === 0}
                      onClick={() => setConfirmClearHistory(true)}
                    >
                      Clear
                    </Button>
                  </div>
                  <input
                    className="ds-input"
                    placeholder="Search redacted commands..."
                    value={historySearch}
                    onChange={(e) => setHistorySearch(e.target.value)}
                  />
                  <div className="ds-terminal-drawer__list">
                    {filteredHistory.length === 0 ? (
                      <p className="ds-muted" style={{ fontSize: 12.5 }}>
                        No recorded terminal commands yet.
                      </p>
                    ) : (
                      filteredHistory.map((item) => (
                        <div key={item.id} className="ds-terminal-drawer__item">
                          <div className="ds-terminal-drawer__item-info">
                            <code>{item.command_redacted}</code>
                            <span className="ds-terminal-drawer__cwd mono" title={item.working_directory}>
                              {item.working_directory}
                            </span>
                          </div>
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={!activeSession?.live}
                            onClick={() => handleRunPresetOrHistory(item.command_redacted)}
                          >
                            <Play size={12} /> Re-run
                          </Button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </Card>
          )}
        </div>
      )}

      <TerminalProfileModal
        open={profileModalOpen}
        shells={shells}
        profiles={profiles}
        onClose={() => setProfileModalOpen(false)}
        onCreateProfile={async (payload) => {
          const created = await createTerminalProfile(payload);
          setProfiles((prev) => [...prev, created]);
        }}
        onDeleteProfile={async (id) => {
          await deleteTerminalProfile(id);
          setProfiles((prev) => prev.filter((p) => p.id !== id));
        }}
      />

      <ConfirmDialog
        open={Boolean(confirmCloseSession)}
        title="Close Terminal Session?"
        message={`Terminate shell session "${confirmCloseSession?.name || ''}"? Any running foreground command inside it will be stopped.`}
        confirmLabel="Close Session"
        onCancel={() => setConfirmCloseSession(null)}
        onConfirm={handleCloseConfirmed}
      />

      <ConfirmDialog
        open={confirmClearHistory}
        title="Clear Command History?"
        message="Remove all saved terminal command history entries from the local DevStation database?"
        confirmLabel="Clear History"
        onCancel={() => setConfirmClearHistory(false)}
        onConfirm={async () => {
          await clearCommandHistory();
          setHistory([]);
          setConfirmClearHistory(false);
        }}
      />
    </div>
  );
}
