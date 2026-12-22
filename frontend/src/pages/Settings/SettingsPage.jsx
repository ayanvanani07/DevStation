import { useEffect, useState } from 'react';
import {
  Activity,
  Check,
  DatabaseBackup,
  KeyRound,
  Link2,
  RefreshCw,
  RotateCcw,
  Shield,
  ShieldAlert,
  SlidersHorizontal,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { MOTION_MODES, useMotionContext } from '../../motion';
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

export function SettingsPage({ agentState }) {
  const desktopMode = agentState?.isDesktop ?? isDesktopClient();
  const { mode: motionMode, setMode: setMotionMode, effectiveReduced } = useMotionContext();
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
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function refreshAll() {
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

  return (
    <div className="set-page">
      <div className="set-header">
        <div>
          <h1>Settings, Web Pairing & Security</h1>
          <p className="set-subtitle">
            Manage browser-to-agent pairing, scoped permissions, network posture, verified SQLite backups, and diagnostics.
          </p>
        </div>
        <div className="set-actions">
          <Badge variant={desktopMode ? 'active' : authSnapshot.hasPairedToken ? 'active' : 'muted'}>
            {desktopMode
              ? 'Desktop Mode (Privileged)'
              : authSnapshot.hasPairedToken
                ? 'Paired Web Session'
                : 'Unpaired Browser'}
          </Badge>
          <Button variant="secondary" size="sm" onClick={refreshAll}>
            <RefreshCw size={13} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <nav className="set-tabs" aria-label="Settings sections">
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              className={`set-tab ${tab === t.id ? 'set-tab--active' : ''}`}
              onClick={() => setTab(t.id)}
            >
              <Icon size={14} />
              <span>{t.label}</span>
            </button>
          );
        })}
      </nav>

      {error && (
        <div className="set-error" role="alert">
          {error}
        </div>
      )}
      {notice && <div className="set-notice">{notice}</div>}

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
                      <div>
                        <div className="set-row-meta">Single-use Pairing Code</div>
                        <div className="set-code-value">{activeCode.pairing_code}</div>
                      </div>
                      <div className="set-row-meta set-mono">
                        Expires at {new Date(activeCode.expires_at).toLocaleTimeString()}
                      </div>
                    </div>
                  )}

                  {pendingPairings.filter((p) => p.status === 'awaiting_approval').length > 0 && (
                    <div className="set-list">
                      <div className="set-row-title">Incoming Approval Requests</div>
                      {pendingPairings
                        .filter((p) => p.status === 'awaiting_approval')
                        .map((ch) => (
                          <div className="set-row" key={ch.challenge_id}>
                            <div>
                              <div className="set-row-title">{ch.device_name || 'Web Client'}</div>
                              <div className="set-row-meta set-mono">
                                Origin: {ch.client_origin || 'loopback'} · Scopes:{' '}
                                {(ch.requested_scopes || []).join(', ')}
                              </div>
                            </div>
                            <div className="set-actions">
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() => handleApprovePairing(ch)}
                              >
                                <Check size={13} />
                                <span>Approve Pairing</span>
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
                  <div className="set-notice">No external browsers have been paired yet.</div>
                ) : (
                  <div className="set-list">
                    {devices.map((dev) => (
                      <div className="set-row" key={dev.device_id}>
                        <div>
                          <div className="set-row-title">
                            {dev.device_name}{' '}
                            <Badge variant={dev.status === 'active' ? 'active' : 'muted'}>
                              {dev.status}
                            </Badge>
                          </div>
                          <div className="set-row-meta set-mono">
                            {dev.client_origin || 'loopback'} · {(dev.allowed_scopes || []).length} scopes
                            {dev.last_active_at
                              ? ` · Active ${new Date(dev.last_active_at).toLocaleTimeString()}`
                              : ''}
                          </div>
                        </div>
                        {dev.status === 'active' && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setRevokeTarget(dev)}
                          >
                            <Trash2 size={13} />
                            <span>Revoke Access</span>
                          </Button>
                        )}
                      </div>
                    ))}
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
                      className="set-input set-mono"
                      value={pairCodeInput}
                      onChange={(e) => setPairCodeInput(e.target.value.toUpperCase())}
                      required
                    />
                  </div>
                  <div className="set-field">
                    <label>Requested Least-Privilege Permissions</label>
                    <div className="set-scope-grid">
                      {scopes.map((sc) => (
                        <label className="set-scope-item" key={sc.scope}>
                          <input
                            type="checkbox"
                            checked={selectedWebScopes.includes(sc.scope)}
                            onChange={() => toggleWebScope(sc.scope)}
                          />
                          <div>
                            <div className="set-row-title">{sc.label}</div>
                            <div className="set-row-meta set-mono">{sc.scope}</div>
                          </div>
                        </label>
                      ))}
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
                      <Button variant="secondary" type="button" onClick={handleWebDisconnect}>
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
                    <div className="set-row">
                      <span className="set-row-title">Granted Scopes</span>
                      <span className="set-mono">
                        {(authSnapshot.sessionInfo.scopes || []).join(', ') || 'None'}
                      </span>
                    </div>
                  </div>
                ) : (
                  <div className="set-notice">
                    Not paired yet. Generate a code in DevStation Desktop under Settings → Web Pairing.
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
            <div className="set-notice">
              <ShieldAlert size={14} style={{ marginRight: 6 }} />
              Network exposure & authentication policies can only be changed inside DevStation Desktop.
            </div>
          ) : networkCfg ? (
            <form className="set-list" onSubmit={handleSaveNetwork}>
              <div className="set-notice">{networkCfg.tls_note}</div>
              <div className="set-row">
                <span className="set-row-title">Agent Socket Binding</span>
                <span className="set-mono">
                  {networkCfg.bind_host}:{networkCfg.port}
                </span>
              </div>
              <label className="set-scope-item">
                <input
                  type="checkbox"
                  checked={networkCfg.require_auth}
                  onChange={(e) =>
                    setNetworkCfg((p) => ({ ...p, require_auth: e.target.checked }))
                  }
                />
                <span>
                  Enforce authentication on all protected API endpoints even over local loopback
                </span>
              </label>
              <label className="set-scope-item">
                <input
                  type="checkbox"
                  checked={networkCfg.lan_enabled}
                  onChange={(e) =>
                    setNetworkCfg((p) => ({ ...p, lan_enabled: e.target.checked }))
                  }
                />
                <span>Allow configured LAN web origins (requires HTTPS proxy for non-loopback)</span>
              </label>
              <div className="set-field">
                <label htmlFor="allowed-origins">Allowed Web Origins (one per line, no wildcards)</label>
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
                  <span>Save Network Policy</span>
                </Button>
              </div>
            </form>
          ) : (
            <div className="set-notice">Loading network policy...</div>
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
              <div className="set-notice">
                Database backup and recovery operations are restricted to DevStation Desktop.
              </div>
            ) : (
              <div className="set-list">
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
                    <span>Create Verified Backup</span>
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
              <div className="set-notice">No backups created yet.</div>
            ) : (
              <div className="set-list">
                {backups.map((bk) => (
                  <div className="set-row" key={bk.id}>
                    <div>
                      <div className="set-row-title set-mono">{bk.filename}</div>
                      <div className="set-row-meta set-mono">
                        {(bk.size_bytes / 1024).toFixed(1)} KB · Schema {bk.schema_version} · Integrity:{' '}
                        {bk.integrity_status}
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
                <div className="set-row">
                  <span className="set-row-title">Versions (App / Agent / API / Schema)</span>
                  <span className="set-mono">
                    {diagnostics.app_version} / {diagnostics.agent_version} / {diagnostics.api_version} /{' '}
                    {diagnostics.schema_version}
                  </span>
                </div>
                <div className="set-row">
                  <span className="set-row-title">OS & Python</span>
                  <span className="set-mono">
                    {diagnostics.os_platform} · Python {diagnostics.python_version}
                  </span>
                </div>
                <div className="set-row">
                  <span className="set-row-title">Active WS Clients & Paired Devices</span>
                  <span className="set-mono">
                    {diagnostics.websocket_clients} WS · {diagnostics.paired_devices_active} active device(s)
                  </span>
                </div>
                <div className="set-log-box">
                  {(diagnostics.recent_log_lines || []).join('\n') || 'No log lines recorded yet.'}
                </div>
              </div>
            ) : (
              <div className="set-notice">
                Connect or pair with the local agent to inspect live diagnostics.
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
                  <span className="set-row-title">Current Version</span>
                  <span className="set-mono">v{updateInfo.current_version}</span>
                </div>
                <div className="set-row">
                  <span className="set-row-title">Update Channel</span>
                  <Badge>{updateInfo.update_channel}</Badge>
                </div>
                <div className="set-notice">
                  <UploadCloud size={14} style={{ marginRight: 6 }} />
                  {updateInfo.message}
                </div>
                <div className="set-list">
                  {(updateInfo.manual_upgrade_steps || []).map((step, i) => (
                    <div className="set-row-meta" key={i}>
                      {step}
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="set-notice">Update status available once connected to agent.</div>
            )}
          </Card>
        </div>
      )}

      {tab === 'motion' && (
        <Card
          title="Motion & Reduced-Motion Accessibility"
          subtitle="Control nonessential animations across DevStation without hiding progress indicators or status feedback."
        >
          <div className="set-list">
            <div className="set-row">
              <div>
                <div className="set-row-title">Active Motion Profile</div>
                <div className="set-row-meta">
                  Current effective reduced-motion enforcement: {effectiveReduced ? 'Reduced (Instant Transitions)' : 'Active'}
                </div>
              </div>
              <Badge variant={effectiveReduced ? 'muted' : 'active'}>{motionMode}</Badge>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              {MOTION_MODES.map((m) => (
                <Button
                  key={m}
                  variant={motionMode === m ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => setMotionMode(m)}
                >
                  {m === 'system'
                    ? 'System Default'
                    : m === 'reduced'
                      ? 'Reduced Motion'
                      : m === 'minimal'
                        ? 'Minimal (Opacity Only)'
                        : 'Balanced Motion'}
                </Button>
              ))}
            </div>
          </div>
        </Card>
      )}

      <ConfirmDialog
        open={Boolean(revokeTarget)}
        title="Revoke Paired Device"
        message={
          revokeTarget
            ? `Immediately revoke access for '${revokeTarget.device_name}'?`
            : ''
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
          restoreTarget
            ? `Restore active SQLite database from '${restoreTarget.filename}'?`
            : ''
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
