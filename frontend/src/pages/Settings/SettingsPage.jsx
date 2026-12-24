import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  DatabaseBackup,
  Info,
  KeyRound,
  Laptop,
  Link2,
  Play,
  RefreshCw,
  RotateCcw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Terminal,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import {
  MOTION_MODES,
  triggerIntroReplay,
  useIntroPreferences,
  useMotionContext,
} from '../../motion';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  getAgentRootUrl,
  getAuthSnapshot,
  getOrCreateWebDeviceIdentity,
  isDesktopClient,
  setWebAgentRootUrl,
} from '../../services/authSessionStore';
import { securityService } from '../../services/securityService';
import './Settings.css';

const TABS = [
  { id: 'pairing', label: 'Web Pairing & Devices', icon: Link2 },
  { id: 'network', label: 'Network & Auth Policy', icon: Shield },
  { id: 'backups', label: 'Database Backups', icon: DatabaseBackup },
  { id: 'diagnostics', label: 'Diagnostics & Updates', icon: Activity },
  { id: 'motion', label: 'Motion & Accessibility', icon: SlidersHorizontal },
];

const MOTION_META = {
  system: {
    title: 'System Default',
    description: 'Follow your OS prefers-reduced-motion accessibility preference automatically.',
  },
  balanced: {
    title: 'Balanced Motion',
    description: 'Smooth micro-interactions, tab transitions, and loading feedback at crisp speeds.',
  },
  minimal: {
    title: 'Minimal (Opacity Only)',
    description: 'Keep gentle fade feedback while disabling sliding or scaling movements.',
  },
  reduced: {
    title: 'Reduced Motion',
    description: 'Instant state transitions while preserving progress indicators and status updates.',
  },
};

export function SettingsPage({ agentState }) {
  const desktopMode = agentState?.isDesktop ?? isDesktopClient();
  const { mode: motionMode, setMode: setMotionMode, effectiveReduced } = useMotionContext();
  const { preferences: introPrefs, updatePreferences: updateIntroPrefs } = useIntroPreferences();
  const [tab, setTab] = useState('pairing');
  const [scopes, setScopes] = useState([]);
  const [pendingPairings, setPendingPairings] = useState([]);
  const [devices, setDevices] = useState([]);
  const [activeCode, setActiveCode] = useState(null);
  const [networkCfg, setNetworkCfg] = useState(null);
  const [originsText, setOriginsText] = useState('');
  const [backups, setBackups] = useState([]);
  const [backupNotes, setBackupNotes] = useState('');
  const [integrity, setIntegrity] = useState(null);
  const [diagnostics, setDiagnostics] = useState(null);
  const [updateInfo, setUpdateInfo] = useState(null);

  // Web browser pairing wizard state
  const [webAgentUrl, setWebAgentUrl] = useState(() => getAgentRootUrl());
  const [pairCodeInput, setPairCodeInput] = useState('');
  const [selectedWebScopes, setSelectedWebScopes] = useState([
    'system.read',
    'monitoring.read',
    'projects.read',
    'git.read',
    'docker.read',
  ]);
  const [claimState, setClaimState] = useState(null);
  const [authSnapshot, setAuthSnapshot] = useState(() => getAuthSnapshot());

  // Confirmations & feedback
  const [revokeTarget, setRevokeTarget] = useState(null);
  const [restoreTarget, setRestoreTarget] = useState(null);
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [copiedCode, setCopiedCode] = useState(false);
  const [copiedLogs, setCopiedLogs] = useState(false);
  const copyTimerRef = useRef(null);
  const logCopyTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
      if (logCopyTimerRef.current) window.clearTimeout(logCopyTimerRef.current);
    };
  }, []);

  async function refreshAll() {
    setRefreshing(true);
    setError('');
    try {
      const scopeList = await securityService.listScopes();
      setScopes(scopeList);
      setAuthSnapshot(getAuthSnapshot());

      if (desktopMode) {
        const [pend, devs, net, bkList, integ, diag, upd] = await Promise.all([
          securityService.listPendingPairings(),
          securityService.listDevices(),
          securityService.getNetworkSettings(),
          securityService.listBackups(),
          securityService.checkIntegrity(),
          securityService.getDiagnostics(),
          securityService.checkUpdates(),
        ]);
        setPendingPairings(pend);
        setDevices(devs);
        setNetworkCfg(net);
        setOriginsText((net.allowed_web_origins || []).join('\n'));
        setBackups(bkList);
        setIntegrity(integ);
        setDiagnostics(diag);
        setUpdateInfo(upd);
      } else if (getAuthSnapshot().hasPairedToken) {
        const [diag, upd] = await Promise.all([
          securityService.getDiagnostics().catch(() => null),
          securityService.checkUpdates().catch(() => null),
        ]);
        setDiagnostics(diag);
        setUpdateInfo(upd);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setRefreshing(false);
    }
  }

  useEffect(() => {
    let active = true;
    securityService
      .listScopes()
      .then(async (scopeList) => {
        if (!active) return;
        setScopes(scopeList);
        setAuthSnapshot(getAuthSnapshot());
        if (desktopMode) {
          const [pend, devs, net, bkList, integ, diag, upd] = await Promise.all([
            securityService.listPendingPairings(),
            securityService.listDevices(),
            securityService.getNetworkSettings(),
            securityService.listBackups(),
            securityService.checkIntegrity(),
            securityService.getDiagnostics(),
            securityService.checkUpdates(),
          ]);
          if (!active) return;
          setPendingPairings(pend);
          setDevices(devs);
          setNetworkCfg(net);
          setOriginsText((net.allowed_web_origins || []).join('\n'));
          setBackups(bkList);
          setIntegrity(integ);
          setDiagnostics(diag);
          setUpdateInfo(upd);
        } else if (getAuthSnapshot().hasPairedToken) {
          const [diag, upd] = await Promise.all([
            securityService.getDiagnostics().catch(() => null),
            securityService.checkUpdates().catch(() => null),
          ]);
          if (!active) return;
          setDiagnostics(diag);
          setUpdateInfo(upd);
        }
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [desktopMode]);

  function handleCopyPairingCode() {
    if (!activeCode?.pairing_code) return;
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(activeCode.pairing_code).catch(() => {});
    }
    setCopiedCode(true);
    if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => setCopiedCode(false), 1500);
  }

  function handleCopyLogs() {
    const text = (diagnostics?.recent_log_lines || []).join('\n');
    if (!text) return;
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text).catch(() => {});
    }
    setCopiedLogs(true);
    if (logCopyTimerRef.current) window.clearTimeout(logCopyTimerRef.current);
    logCopyTimerRef.current = window.setTimeout(() => setCopiedLogs(false), 1500);
  }

  async function handleGenerateCode() {
    setError('');
    setNotice('');
    try {
      const res = await securityService.initiatePairing(180);
      setActiveCode(res);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleApprovePairing(challenge) {
    setError('');
    setNotice('');
    try {
      await securityService.approvePairing(challenge.challenge_id, challenge.requested_scopes);
      setNotice(`Approved pairing for '${challenge.device_name || 'Web Client'}'.`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRejectPairing(challenge) {
    setError('');
    try {
      await securityService.rejectPairing(challenge.challenge_id);
      setNotice(`Rejected pairing request from '${challenge.device_name || 'Web Client'}'.`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRevokeConfirm() {
    if (!revokeTarget) return;
    setBusy(true);
    setError('');
    try {
      await securityService.revokeDevice(revokeTarget.device_id);
      setNotice(`Revoked '${revokeTarget.device_name}' and terminated its sessions & WebSockets.`);
      setRevokeTarget(null);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRequestWebPairing(e) {
    e.preventDefault();
    setError('');
    setNotice('');
    setBusy(true);
    try {
      setWebAgentRootUrl(webAgentUrl);
      const ident = getOrCreateWebDeviceIdentity();
      const res = await securityService.requestWebPairing({
        pairing_code: pairCodeInput.trim(),
        device_name: ident.deviceName,
        device_id: ident.deviceId,
        requested_scopes: selectedWebScopes,
      });
      setClaimState(res);
      setNotice('Pairing code submitted. Please approve this device inside DevStation Desktop.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCheckAndCompleteWebPairing() {
    if (!claimState) return;
    setError('');
    setBusy(true);
    try {
      const status = await securityService.pollPairingStatus(
        claimState.challenge_id,
        claimState.claim_secret
      );
      if (status.status === 'approved') {
        const tok = await securityService.exchangeWebPairing(
          claimState.challenge_id,
          claimState.claim_secret
        );
        setClaimState(null);
        setPairCodeInput('');
        setAuthSnapshot(getAuthSnapshot());
        setNotice(`Paired successfully as '${tok.device.device_name}'.`);
        agentState?.retry?.();
        await refreshAll();
      } else {
        setClaimState((prev) => ({ ...prev, status: status.status }));
        setNotice(`Current pairing status: ${status.status}.`);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleWebDisconnect() {
    setError('');
    try {
      await securityService.logoutPairedSession();
      setAuthSnapshot(getAuthSnapshot());
      setNotice('Disconnected paired browser session cleanly.');
      agentState?.retry?.();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveNetwork(e) {
    e.preventDefault();
    if (!networkCfg) return;
    setError('');
    setNotice('');
    setBusy(true);
    try {
      const parsedOrigins = originsText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);
      const updated = await securityService.updateNetworkSettings({
        lan_enabled: networkCfg.lan_enabled,
        require_auth: networkCfg.require_auth,
        allowed_web_origins: parsedOrigins,
      });
      setNetworkCfg(updated);
      setOriginsText((updated.allowed_web_origins || []).join('\n'));
      setNotice('Network security policy updated.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateBackup() {
    setError('');
    setNotice('');
    setBusy(true);
    try {
      const created = await securityService.createBackup(backupNotes);
      setBackupNotes('');
      setNotice(`Created verified backup '${created.filename}' (${created.integrity_status}).`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyBackup(bk) {
    setError('');
    try {
      const res = await securityService.verifyBackup(bk.id);
      setNotice(res.message);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleConfirmRestore() {
    if (!restoreTarget) return;
    setBusy(true);
    setError('');
    try {
      const res = await securityService.restoreBackup(restoreTarget.id, true);
      setNotice(res.message);
      setRestoreTarget(null);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleWebScope(scopeName) {
    setSelectedWebScopes((prev) =>
      prev.includes(scopeName) ? prev.filter((s) => s !== scopeName) : [...prev, scopeName]
    );
  }

  const awaitingApprovals = pendingPairings.filter((p) => p.status === 'awaiting_approval');
  const activeDevicesCount = devices.filter((d) => d.status === 'active').length;
  const originLineCount = originsText
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean).length;
  const logLines = diagnostics?.recent_log_lines || [];
  const integrityOk = String(integrity?.integrity_check || '').toLowerCase() === 'ok';

  return (
    <div className="set-page">
      <div className="set-header">
        <div>
          <h1>Settings, Web Pairing &amp; Security</h1>
          <p className="set-subtitle">
            Manage browser-to-agent pairing, scoped permissions, network posture, verified SQLite
            backups, and diagnostics.
          </p>
        </div>
        <div className="set-actions">
          <span
            className={`set-mode-pill ${
              desktopMode || authSnapshot.hasPairedToken ? 'is-active' : 'is-warn'
            }`}
          >
            <span className="set-mode-dot" aria-hidden="true" />
            <span>
              {desktopMode
                ? 'Desktop Mode (Privileged)'
                : authSnapshot.hasPairedToken
                  ? 'Paired Web Session'
                  : 'Unpaired Browser'}
            </span>
          </span>
          <Button variant="secondary" size="sm" onClick={refreshAll} disabled={refreshing}>
            <RefreshCw size={13} className={refreshing ? 'ds-spin' : ''} />
            <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
          </Button>
        </div>
      </div>

      <div className="set-stats">
        <div className={`set-stat ${desktopMode || authSnapshot.hasPairedToken ? 'is-ok' : 'is-warn'}`}>
          <div className="set-stat__body">
            <span className="set-stat__label">Client Mode</span>
            <span className="set-stat__value">
              {desktopMode ? 'Desktop' : authSnapshot.hasPairedToken ? 'Paired Web' : 'Unpaired'}
            </span>
            <span className="set-stat__sub">
              {desktopMode ? 'Full local OS controls' : 'Scoped browser session'}
            </span>
          </div>
          <span className="set-stat__icon" aria-hidden="true">
            <ShieldCheck size={16} />
          </span>
        </div>

        <div className={`set-stat ${awaitingApprovals.length > 0 ? 'is-warn' : 'is-info'}`}>
          <div className="set-stat__body">
            <span className="set-stat__label">
              {desktopMode ? 'Paired Devices' : 'Granted Scopes'}
            </span>
            <span className="set-stat__value">
              {desktopMode
                ? `${activeDevicesCount} / ${devices.length}`
                : (authSnapshot.sessionInfo?.scopes || []).length}
            </span>
            <span className="set-stat__sub">
              {desktopMode
                ? awaitingApprovals.length > 0
                  ? `${awaitingApprovals.length} awaiting approval`
                  : 'Active browser clients'
                : 'Least-privilege access'}
            </span>
          </div>
          <span className="set-stat__icon" aria-hidden="true">
            <Laptop size={16} />
          </span>
        </div>

        <div className={`set-stat ${integrityOk ? 'is-ok' : ''}`}>
          <div className="set-stat__body">
            <span className="set-stat__label">
              {desktopMode ? 'Database Health' : 'Agent Link'}
            </span>
            <span className="set-stat__value">
              {desktopMode
                ? integrity?.integrity_check
                  ? integrity.integrity_check.toUpperCase()
                  : '—'
                : diagnostics
                  ? `v${diagnostics.agent_version}`
                  : 'Offline'}
            </span>
            <span className="set-stat__sub">
              {desktopMode
                ? `${backups.length} backup${backups.length === 1 ? '' : 's'} stored`
                : 'Live diagnostics link'}
            </span>
          </div>
          <span className="set-stat__icon" aria-hidden="true">
            <DatabaseBackup size={16} />
          </span>
        </div>

        <div className="set-stat">
          <div className="set-stat__body">
            <span className="set-stat__label">Motion Profile</span>
            <span className="set-stat__value">{MOTION_META[motionMode]?.title || motionMode}</span>
            <span className="set-stat__sub">
              {effectiveReduced ? 'Reduced transitions active' : 'Animations enabled'}
            </span>
          </div>
          <span className="set-stat__icon" aria-hidden="true">
            <SlidersHorizontal size={16} />
          </span>
        </div>
      </div>

      <div className="set-tabs-wrap">
        <nav className="set-tabs" role="tablist" aria-label="Settings sections">
          {TABS.map((t) => {
            const Icon = t.icon;
            const showPendingCount = t.id === 'pairing' && desktopMode && awaitingApprovals.length > 0;
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                className={`set-tab ${tab === t.id ? 'set-tab--active' : ''}`}
                onClick={() => setTab(t.id)}
              >
                <Icon size={14} aria-hidden="true" />
                <span>{t.label}</span>
                {showPendingCount && (
                  <span className="set-tab__count">{awaitingApprovals.length}</span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {error && (
        <div className="set-banner is-error" role="alert">
          <span className="set-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
          <button
            type="button"
            className="set-banner__close"
            onClick={() => setError('')}
            aria-label="Dismiss error"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {notice && (
        <div className="set-banner is-info" role="status">
          <span className="set-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="set-banner__close"
            onClick={() => setNotice('')}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {tab === 'pairing' && (
        <>
          {desktopMode ? (
            <div className="set-grid-2">
              <Card
                title="Pair a Web Browser"
                subtitle="Generate a single-use 3-minute pairing code. Browsers never access local OS files without explicit desktop approval."
              >
                <div className="set-list">
                  <div className="set-actions">
                    <Button variant="primary" size="sm" onClick={handleGenerateCode}>
                      <KeyRound size={14} />
                      <span>Generate Pairing Code</span>
                    </Button>
                  </div>

                  {activeCode && (
                    <div className="set-code-box">
                      <div className="set-code-box__meta">
                        <span className="set-section-label">Single-use Pairing Code</span>
                        <div className="set-code-value">{activeCode.pairing_code}</div>
                      </div>
                      <div className="set-code-side">
                        <Button variant="secondary" size="sm" onClick={handleCopyPairingCode}>
                          {copiedCode ? <Check size={13} /> : <Copy size={13} />}
                          <span>{copiedCode ? 'Copied' : 'Copy Code'}</span>
                        </Button>
                        <span className="set-chip is-info">
                          Expires {new Date(activeCode.expires_at).toLocaleTimeString()}
                        </span>
                      </div>
                    </div>
                  )}

                  {awaitingApprovals.length > 0 && (
                    <div className="set-list">
                      <span className="set-section-label">
                        Incoming Approval Requests ({awaitingApprovals.length})
                      </span>
                      {awaitingApprovals.map((ch) => (
                        <div className="set-row is-pending" key={ch.challenge_id}>
                          <div className="set-row__info">
                            <div className="set-row-title">
                              <span>{ch.device_name || 'Web Client'}</span>
                              <span className="set-chip is-warn">Pending</span>
                            </div>
                            <div className="set-row-meta set-mono">
                              Origin: {ch.client_origin || 'loopback'}
                            </div>
                            {(ch.requested_scopes || []).length > 0 && (
                              <div className="set-chips">
                                {ch.requested_scopes.map((sc) => (
                                  <span key={sc} className="set-chip">
                                    {sc}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                          <div className="set-actions">
                            <Button
                              variant="primary"
                              size="sm"
                              onClick={() => handleApprovePairing(ch)}
                            >
                              <Check size={13} />
                              <span>Approve</span>
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => handleRejectPairing(ch)}
                            >
                              <X size={13} />
                              <span>Reject</span>
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </Card>

              <Card
                title="Paired Browser Devices"
                subtitle={`${devices.length} registered device(s) · Revoking invalidates sessions and closes live WebSockets immediately`}
              >
                {devices.length === 0 ? (
                  <div className="set-empty">
                    <span className="set-empty__icon" aria-hidden="true">
                      <Laptop size={18} />
                    </span>
                    <span>No external browsers have been paired yet.</span>
                  </div>
                ) : (
                  <div className="set-list">
                    {devices.map((dev) => {
                      const isActive = dev.status === 'active';
                      return (
                        <div className="set-row" key={dev.device_id}>
                          <div className="set-row__info">
                            <div className="set-row-title">
                              <span>{dev.device_name}</span>
                              <span className={`set-chip ${isActive ? 'is-ok' : ''}`}>
                                {dev.status}
                              </span>
                            </div>
                            <div className="set-row-meta set-mono">
                              {dev.client_origin || 'loopback'} · {(dev.allowed_scopes || []).length}{' '}
                              scopes
                              {dev.last_active_at
                                ? ` · Active ${new Date(dev.last_active_at).toLocaleTimeString()}`
                                : ''}
                            </div>
                          </div>
                          {isActive && (
                            <Button
                              variant="secondary"
                              size="sm"
                              className="set-danger-btn"
                              onClick={() => setRevokeTarget(dev)}
                            >
                              <Trash2 size={13} />
                              <span>Revoke</span>
                            </Button>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </Card>
            </div>
          ) : (
            <div className="set-grid-2">
              <Card
                title="Connect Web App to DevStation Desktop Agent"
                subtitle="Enter the 8-character pairing code shown on your DevStation Desktop app."
              >
                <form className="set-list" onSubmit={handleRequestWebPairing}>
                  <div className="set-field">
                    <label htmlFor="web-agent-url">Agent Endpoint URL</label>
                    <input
                      id="web-agent-url"
                      type="url"
                      className="set-input set-mono"
                      value={webAgentUrl}
                      onChange={(e) => setWebAgentUrl(e.target.value)}
                      required
                    />
                  </div>
                  <div className="set-field">
                    <label htmlFor="web-pair-code">Desktop Pairing Code</label>
                    <input
                      id="web-pair-code"
                      type="text"
                      placeholder="XXXX-XXXX"
                      className="set-input set-mono set-code-input"
                      value={pairCodeInput}
                      onChange={(e) => setPairCodeInput(e.target.value.toUpperCase())}
                      required
                    />
                  </div>
                  <div className="set-field">
                    <div className="set-field__label-row">
                      <label>Requested Least-Privilege Permissions</label>
                      <span className="set-field__meta">
                        {selectedWebScopes.length} selected
                      </span>
                    </div>
                    <div className="set-scope-grid">
                      {scopes.map((sc) => {
                        const checked = selectedWebScopes.includes(sc.scope);
                        return (
                          <label
                            className={`set-scope-item ${checked ? 'is-checked' : ''}`}
                            key={sc.scope}
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleWebScope(sc.scope)}
                            />
                            <div className="set-scope-item__copy">
                              <span className="set-row-title">{sc.label}</span>
                              <span className="set-row-meta set-mono">{sc.scope}</span>
                            </div>
                          </label>
                        );
                      })}
                    </div>
                  </div>
                  <div className="set-actions">
                    <Button variant="primary" type="submit" disabled={busy}>
                      <Link2 size={14} />
                      <span>{busy ? 'Submitting...' : 'Request Pairing'}</span>
                    </Button>
                    {claimState && (
                      <Button
                        variant="secondary"
                        type="button"
                        onClick={handleCheckAndCompleteWebPairing}
                        disabled={busy}
                      >
                        <RefreshCw size={14} />
                        <span>Check Desktop Approval</span>
                      </Button>
                    )}
                    {authSnapshot.hasPairedToken && (
                      <Button
                        variant="secondary"
                        type="button"
                        className="set-danger-btn"
                        onClick={handleWebDisconnect}
                      >
                        <span>Disconnect Paired Session</span>
                      </Button>
                    )}
                  </div>
                </form>
              </Card>

              <Card
                title="Active Browser Connection"
                subtitle="Browser access respects Desktop-approved scopes and excludes direct OS dialogs."
              >
                {authSnapshot.sessionInfo ? (
                  <div className="set-list">
                    <div className="set-row">
                      <span className="set-row-title">Device Name</span>
                      <span className="set-mono">{authSnapshot.sessionInfo.device_name}</span>
                    </div>
                    <div className="set-field">
                      <span className="set-section-label">Granted Scopes</span>
                      {(authSnapshot.sessionInfo.scopes || []).length > 0 ? (
                        <div className="set-chips">
                          {authSnapshot.sessionInfo.scopes.map((sc) => (
                            <span key={sc} className="set-chip is-ok">
                              {sc}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="set-row-meta">None</span>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="set-empty">
                    <span className="set-empty__icon" aria-hidden="true">
                      <Link2 size={18} />
                    </span>
                    <span>
                      Not paired yet. Generate a code in DevStation Desktop under Settings → Web
                      Pairing.
                    </span>
                  </div>
                )}
              </Card>
            </div>
          )}
        </>
      )}

      {tab === 'network' && (
        <Card
          title="Local Agent Network & Origin Policy"
          subtitle="Desktop agent defaults strictly to loopback (127.0.0.1). Wildcard CORS is forbidden."
        >
          {!desktopMode ? (
            <div className="set-callout is-warn">
              <ShieldAlert size={16} className="set-callout__icon" aria-hidden="true" />
              <span>
                Network exposure &amp; authentication policies can only be changed inside DevStation
                Desktop.
              </span>
            </div>
          ) : networkCfg ? (
            <form className="set-list" onSubmit={handleSaveNetwork}>
              <div className="set-callout">
                <Info size={16} className="set-callout__icon" aria-hidden="true" />
                <span>{networkCfg.tls_note}</span>
              </div>

              <div className="set-row">
                <div className="set-row__info">
                  <span className="set-row-title">Agent Socket Binding</span>
                  <span className="set-row-meta">Local HTTP &amp; WebSocket listener address</span>
                </div>
                <span className="set-chip is-info">
                  {networkCfg.bind_host}:{networkCfg.port}
                </span>
              </div>

              <label
                className={`set-scope-item ${networkCfg.require_auth ? 'is-checked' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={networkCfg.require_auth}
                  onChange={(e) =>
                    setNetworkCfg((p) => ({ ...p, require_auth: e.target.checked }))
                  }
                />
                <div className="set-scope-item__copy">
                  <span className="set-row-title">Enforce Authentication</span>
                  <span className="set-row-meta">
                    Require authentication on all protected API endpoints even over local loopback
                  </span>
                </div>
              </label>

              <label
                className={`set-scope-item ${networkCfg.lan_enabled ? 'is-checked-warn' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={networkCfg.lan_enabled}
                  onChange={(e) =>
                    setNetworkCfg((p) => ({ ...p, lan_enabled: e.target.checked }))
                  }
                />
                <div className="set-scope-item__copy">
                  <span className="set-row-title">Allow Configured LAN Web Origins</span>
                  <span className="set-row-meta">
                    Requires an HTTPS proxy for non-loopback origins
                  </span>
                </div>
              </label>

              <div className="set-field">
                <div className="set-field__label-row">
                  <label htmlFor="allowed-origins">
                    Allowed Web Origins (one per line, no wildcards)
                  </label>
                  <span className="set-field__meta">
                    {originLineCount} origin{originLineCount === 1 ? '' : 's'}
                  </span>
                </div>
                <textarea
                  id="allowed-origins"
                  rows={4}
                  className="set-textarea set-mono"
                  value={originsText}
                  onChange={(e) => setOriginsText(e.target.value)}
                />
              </div>

              <div className="set-actions">
                <Button variant="primary" type="submit" disabled={busy}>
                  <ShieldCheck size={14} />
                  <span>{busy ? 'Saving...' : 'Save Network Policy'}</span>
                </Button>
              </div>
            </form>
          ) : (
            <div className="set-empty">Loading network policy...</div>
          )}
        </Card>
      )}

      {tab === 'backups' && (
        <div className="set-grid-2">
          <Card
            title="Database Integrity & Backup Creation"
            subtitle={
              integrity
                ? `SQLite integrity: ${integrity.integrity_check} · Schema v${integrity.schema_version}`
                : 'SQLite WAL online snapshot'
            }
          >
            {!desktopMode ? (
              <div className="set-callout is-warn">
                <ShieldAlert size={16} className="set-callout__icon" aria-hidden="true" />
                <span>
                  Database backup and recovery operations are restricted to DevStation Desktop.
                </span>
              </div>
            ) : (
              <div className="set-list">
                {integrity && (
                  <div className="set-row">
                    <div className="set-row__info">
                      <span className="set-row-title">Integrity Check</span>
                      <span className="set-row-meta set-mono">
                        Schema v{integrity.schema_version}
                      </span>
                    </div>
                    <span className={`set-chip ${integrityOk ? 'is-ok' : 'is-warn'}`}>
                      {integrity.integrity_check}
                    </span>
                  </div>
                )}
                <div className="set-field">
                  <label htmlFor="backup-notes">Backup Note (optional)</label>
                  <input
                    id="backup-notes"
                    type="text"
                    className="set-input"
                    placeholder="Before upgrade / milestone snapshot..."
                    value={backupNotes}
                    onChange={(e) => setBackupNotes(e.target.value)}
                  />
                </div>
                <div className="set-actions">
                  <Button variant="primary" size="sm" onClick={handleCreateBackup} disabled={busy}>
                    <DatabaseBackup size={14} />
                    <span>{busy ? 'Creating...' : 'Create Verified Backup'}</span>
                  </Button>
                </div>
              </div>
            )}
          </Card>

          <Card
            title="Available Backups"
            subtitle="Backups live in %USERPROFILE%\.devstation\backups with SHA-256 verification."
          >
            {backups.length === 0 ? (
              <div className="set-empty">
                <span className="set-empty__icon" aria-hidden="true">
                  <DatabaseBackup size={18} />
                </span>
                <span>No backups created yet.</span>
              </div>
            ) : (
              <div className="set-list">
                {backups.map((bk) => (
                  <div className="set-row" key={bk.id}>
                    <div className="set-row__info">
                      <div className="set-row-title set-mono">{bk.filename}</div>
                      <div className="set-chips">
                        <span className="set-chip">{(bk.size_bytes / 1024).toFixed(1)} KB</span>
                        <span className="set-chip">Schema {bk.schema_version}</span>
                        <span
                          className={`set-chip ${
                            String(bk.integrity_status).toLowerCase() === 'ok' ||
                            String(bk.integrity_status).toLowerCase() === 'verified'
                              ? 'is-ok'
                              : 'is-info'
                          }`}
                        >
                          {bk.integrity_status}
                        </span>
                      </div>
                    </div>
                    {desktopMode && (
                      <div className="set-actions">
                        <Button variant="secondary" size="sm" onClick={() => handleVerifyBackup(bk)}>
                          <span>Verify</span>
                        </Button>
                        <Button variant="primary" size="sm" onClick={() => setRestoreTarget(bk)}>
                          <RotateCcw size={13} />
                          <span>Restore</span>
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === 'diagnostics' && (
        <div className="set-grid-2">
          <Card
            title="Diagnostics Snapshot"
            subtitle="Redacted health, schema, WebSocket, and recent log diagnostics."
          >
            {diagnostics ? (
              <div className="set-list">
                <div className="set-mini-grid">
                  <div className="set-mini-tile">
                    <span className="set-mini-tile__label">App / Agent</span>
                    <span className="set-mini-tile__val">
                      {diagnostics.app_version} / {diagnostics.agent_version}
                    </span>
                  </div>
                  <div className="set-mini-tile">
                    <span className="set-mini-tile__label">API / Schema</span>
                    <span className="set-mini-tile__val">
                      {diagnostics.api_version} / {diagnostics.schema_version}
                    </span>
                  </div>
                  <div className="set-mini-tile">
                    <span className="set-mini-tile__label">OS &amp; Python</span>
                    <span className="set-mini-tile__val">
                      {diagnostics.os_platform} · Py {diagnostics.python_version}
                    </span>
                  </div>
                  <div className="set-mini-tile">
                    <span className="set-mini-tile__label">Live Clients</span>
                    <span className="set-mini-tile__val">
                      {diagnostics.websocket_clients} WS · {diagnostics.paired_devices_active}{' '}
                      device(s)
                    </span>
                  </div>
                </div>

                <div className="set-log-surface">
                  <div className="set-log-surface__bar">
                    <span className="set-log-surface__title">
                      <Terminal size={12} aria-hidden="true" />
                      <span>Recent Log Output</span>
                    </span>
                    <div className="set-actions">
                      <span className="set-field__meta">{logLines.length} lines</span>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={handleCopyLogs}
                        disabled={logLines.length === 0}
                      >
                        {copiedLogs ? <Check size={12} /> : <Copy size={12} />}
                        <span>{copiedLogs ? 'Copied' : 'Copy'}</span>
                      </Button>
                    </div>
                  </div>
                  <pre className="set-log-box">
                    {logLines.join('\n') || 'No log lines recorded yet.'}
                  </pre>
                </div>
              </div>
            ) : (
              <div className="set-empty">
                <span className="set-empty__icon" aria-hidden="true">
                  <Activity size={18} />
                </span>
                <span>Connect or pair with the local agent to inspect live diagnostics.</span>
              </div>
            )}
          </Card>

          <Card
            title="Release & Update Strategy"
            subtitle="Honest local version verification and safe upgrade instructions."
          >
            {updateInfo ? (
              <div className="set-list">
                <div className="set-row">
                  <div className="set-row__info">
                    <span className="set-row-title">Current Version</span>
                    <span className="set-row-meta">Installed local build</span>
                  </div>
                  <div className="set-actions">
                    <span className="set-chip is-info">v{updateInfo.current_version}</span>
                    <Badge>{updateInfo.update_channel}</Badge>
                  </div>
                </div>

                <div className="set-callout">
                  <UploadCloud size={16} className="set-callout__icon" aria-hidden="true" />
                  <span>{updateInfo.message}</span>
                </div>

                {updateInfo.platform_family && (
                  <div className="set-row">
                    <div className="set-row__info">
                      <span className="set-row-title">Target &amp; Migration Gate</span>
                      <span className="set-row-meta set-mono">
                        {updateInfo.platform_family}/{updateInfo.architecture} · signature:{' '}
                        {updateInfo.signature_status || 'unconfigured'}
                      </span>
                    </div>
                    <Link to="/system/versions" className="ds-btn ds-btn--secondary ds-btn--sm">
                      Open Version &amp; Channel Manager
                    </Link>
                  </div>
                )}

                {(updateInfo.manual_upgrade_steps || []).length > 0 && (
                  <div className="set-list">
                    <span className="set-section-label">Manual Upgrade Steps</span>
                    <ol className="set-steps">
                      {updateInfo.manual_upgrade_steps.map((step, i) => (
                        <li className="set-step" key={i}>
                          <span className="set-step__num">{i + 1}</span>
                          <span>{step}</span>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
              </div>
            ) : (
              <div className="set-empty">
                <span className="set-empty__icon" aria-hidden="true">
                  <UploadCloud size={18} />
                </span>
                <span>Update status available once connected to agent.</span>
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === 'motion' && (
        <div className="set-grid-2">
          <Card
            title="Motion & Reduced-Motion Accessibility"
            subtitle="Control nonessential animations across DevStation without hiding progress indicators or status feedback."
          >
            <div className="set-list">
              <div className="set-row">
                <div className="set-row__info">
                  <span className="set-row-title">Active Motion Profile</span>
                  <span className="set-row-meta">
                    Current effective reduced-motion enforcement:{' '}
                    {effectiveReduced ? 'Reduced (Instant Transitions)' : 'Active'}
                  </span>
                </div>
                <span className={`set-chip ${effectiveReduced ? '' : 'is-ok'}`}>
                  {effectiveReduced ? 'Reduced' : 'Active'} · {motionMode}
                </span>
              </div>

              <div className="set-motion-grid" role="radiogroup" aria-label="Motion profile">
                {MOTION_MODES.map((m) => {
                  const isSelected = motionMode === m;
                  const meta = MOTION_META[m] || {
                    title: m,
                    description: 'Custom motion profile setting.',
                  };
                  return (
                    <button
                      key={m}
                      type="button"
                      role="radio"
                      aria-checked={isSelected}
                      className={`set-motion-card ${isSelected ? 'is-active' : ''}`}
                      onClick={() => setMotionMode(m)}
                    >
                      <div className="set-motion-card__head">
                        <span className="set-motion-card__title">{meta.title}</span>
                        <span className="set-motion-card__check" aria-hidden="true">
                          <Check size={11} />
                        </span>
                      </div>
                      <span className="set-motion-card__desc">{meta.description}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </Card>

          <Card
            title="Intro Experience & Startup Splash"
            subtitle="Configure branded startup sequences for DevStation Desktop and Website visits."
          >
            <div className="set-list">
              <label
                className={`set-scope-item ${introPrefs.showDesktopSplash ? 'is-checked' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={introPrefs.showDesktopSplash}
                  onChange={(e) => updateIntroPrefs({ showDesktopSplash: e.target.checked })}
                />
                <span className="set-scope-item__copy">
                  <span className="set-row-title">Show intro on desktop startup</span>
                  <span className="set-row-meta">
                    Displays lightweight Electron splash window while local agent and UI initialize.
                  </span>
                </span>
              </label>

              <label
                className={`set-scope-item ${introPrefs.showWebsiteIntro ? 'is-checked' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={introPrefs.showWebsiteIntro}
                  onChange={(e) => updateIntroPrefs({ showWebsiteIntro: e.target.checked })}
                />
                <span className="set-scope-item__copy">
                  <span className="set-row-title">Show intro on website first visit</span>
                  <span className="set-row-meta">
                    Plays once per browser session without repeating on internal route navigation.
                  </span>
                </span>
              </label>

              <label
                className={`set-scope-item ${introPrefs.reduceIntroAnimations ? 'is-checked' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={introPrefs.reduceIntroAnimations}
                  onChange={(e) => updateIntroPrefs({ reduceIntroAnimations: e.target.checked })}
                />
                <span className="set-scope-item__copy">
                  <span className="set-row-title">Reduce intro animations</span>
                  <span className="set-row-meta">
                    Switches startup reveals and transitions to instant minimal fades.
                  </span>
                </span>
              </label>

              <label
                className={`set-scope-item ${introPrefs.disableDecorativeAnimations ? 'is-checked' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={introPrefs.disableDecorativeAnimations}
                  onChange={(e) =>
                    updateIntroPrefs({ disableDecorativeAnimations: e.target.checked })
                  }
                />
                <span className="set-scope-item__copy">
                  <span className="set-row-title">Disable decorative animations</span>
                  <span className="set-row-meta">
                    Renders static brand stroke geometry while keeping genuine readiness indicators.
                  </span>
                </span>
              </label>

              <div className="set-actions">
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => triggerIntroReplay({ source: 'settings' })}
                >
                  <Play size={13} />
                  <span>Replay Intro</span>
                </Button>

                {desktopMode && window.devstationDesktop?.replayDesktopSplash && (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => window.devstationDesktop.replayDesktopSplash()}
                  >
                    <Laptop size={13} />
                    <span>Preview Desktop Splash</span>
                  </Button>
                )}
              </div>
            </div>
          </Card>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(revokeTarget)}
        title="Revoke Paired Device"
        message={
          revokeTarget ? `Immediately revoke access for '${revokeTarget.device_name}'?` : ''
        }
        detail="All active sessions and WebSocket connections for this device will be invalidated immediately."
        confirmLabel="Revoke Device"
        busy={busy}
        onConfirm={handleRevokeConfirm}
        onCancel={() => setRevokeTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(restoreTarget)}
        title="Restore Database Backup"
        message={
          restoreTarget ? `Restore active SQLite database from '${restoreTarget.filename}'?` : ''
        }
        detail="DevStation will first verify the backup checksum/integrity and automatically create a pre-restore safety snapshot."
        confirmLabel="Confirm Restore"
        busy={busy}
        onConfirm={handleConfirmRestore}
        onCancel={() => setRestoreTarget(null)}
      />
    </div>
  );
}
