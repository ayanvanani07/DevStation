import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldCheck } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { isDesktopClient } from '../../services/authSessionStore';
import { systemIntelligenceService } from '../../services/systemIntelligenceService';
import { SystemNav } from './SystemNav';
import './System.css';

const CHANNELS = ['manual', 'stable', 'rc', 'beta', 'nightly'];

export function ReleaseInfoPage({ agentState }) {
  const desktopMode = agentState?.isDesktop ?? isDesktopClient();
  const [overview, setOverview] = useState(null);
  const [updateStatus, setUpdateStatus] = useState(null);
  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [verData, updData, relNotes] = await Promise.all([
        systemIntelligenceService.getVersionOverview(),
        systemIntelligenceService.getUpdateStatus(),
        systemIntelligenceService.getReleaseNotes(),
      ]);
      setOverview(verData);
      setUpdateStatus(updData);
      setNotes(relNotes || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load release and version metadata.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      systemIntelligenceService.getVersionOverview(),
      systemIntelligenceService.getUpdateStatus(),
      systemIntelligenceService.getReleaseNotes(),
    ])
      .then(([verData, updData, relNotes]) => {
        if (!active) return;
        setOverview(verData);
        setUpdateStatus(updData);
        setNotes(relNotes || []);
        setError('');
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load release and version metadata.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleChannelChange(nextChannel) {
    if (!desktopMode) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const updated = await systemIntelligenceService.updateReleaseChannel({ channel: nextChannel });
      setOverview((prev) => (prev ? { ...prev, channel_preference: updated } : prev));
      setNotice(`Release channel saved as '${updated.channel}'.`);
      const nextUpd = await systemIntelligenceService.getUpdateStatus();
      setUpdateStatus(nextUpd);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update release channel.');
    } finally {
      setSaving(false);
    }
  }

  const manifest = overview?.manifest;
  const build = overview?.build;
  const mig = overview?.migration_safety;
  const pref = overview?.channel_preference;

  return (
    <div className="ds-sys-page">
      <div className="ds-sys-header">
        <div>
          <h1 className="ds-sys-title">Version Governance & Release Notes</h1>
          <p className="ds-sys-subtitle">
            Centralized semantic version manifest, Desktop/Agent schema compatibility, and safe upgrade verification.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={loading}>
          <RefreshCw size={14} />
          <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
        </Button>
      </div>

      <SystemNav />

      {error && (
        <div className="ds-sys-banner is-warn" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="ds-sys-banner">
          <CheckCircle2 size={16} aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {loading && !overview ? (
        <LoadingSkeleton variant="card" lines={6} />
      ) : overview ? (
        <>
          <div className="ds-sys-grid-2">
            <Card title="Centralized Version Manifest" subtitle="Single source of truth synced across Electron, React, and FastAPI.">
              <div className="ds-sys-kv-list">
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Application Version</span>
                  <span className="ds-sys-kv__val">v{manifest?.version}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">API Contract Version</span>
                  <span className="ds-sys-kv__val">{manifest?.api_version}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Schema Revision / Head</span>
                  <span className="ds-sys-kv__val">
                    {mig?.current_revision} / {mig?.head_revision} ({mig?.schema_in_sync ? 'in sync' : 'mismatch'})
                  </span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Build Mode & Target</span>
                  <span className="ds-sys-kv__val">
                    {build?.packaging_mode} · {build?.platform_family}/{build?.architecture}
                  </span>
                </div>
              </div>
            </Card>

            <Card
              title="Release Channel & Upgrade Safety"
              subtitle="DevStation never auto-installs unsigned packages or skips SQLite migration checks."
            >
              <div className="ds-sys-kv-list">
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Preferred Channel</span>
                  <div className="ds-sys-toolbar">
                    <select
                      aria-label="Preferred release channel"
                      className="ds-sys-select"
                      disabled={!desktopMode || saving}
                      value={pref?.channel || 'manual'}
                      onChange={(e) => handleChannelChange(e.target.value)}
                    >
                      {CHANNELS.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">SQLite Integrity & Upgrade Gate</span>
                  <span className="ds-sys-kv__val">
                    {mig?.integrity_status} · {mig?.safe_to_upgrade ? 'safe_to_upgrade' : 'check_warnings'}
                  </span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Latest Verified Backup</span>
                  <span className="ds-sys-kv__val">
                    {mig?.latest_backup_filename || 'None recorded yet'}
                  </span>
                </div>
                {updateStatus && (
                  <div className="ds-sys-kv">
                    <span className="ds-sys-kv__label">Signature / Manifest Policy</span>
                    <Badge>{updateStatus.signature_status}</Badge>
                  </div>
                )}
              </div>
              {!desktopMode && (
                <div className="ds-sys-banner" style={{ marginTop: 12 }}>
                  <ShieldCheck size={15} aria-hidden="true" />
                  <span>Release channel configuration changes are restricted to DevStation Desktop.</span>
                </div>
              )}
            </Card>
          </div>

          <Card title="Release History & Notes" subtitle="Local SQLite-tracked release changelog entries.">
            <div className="ds-sys-list">
              {notes.map((entry) => (
                <div className="ds-sys-item" key={entry.version}>
                  <div className="ds-sys-item__head">
                    <span className="ds-sys-item__title">{entry.title}</span>
                    <div className="ds-sys-toolbar">
                      <Badge>{entry.channel}</Badge>
                      <span className={`ds-sys-state ${entry.is_current ? 'is-supported' : ''}`}>
                        v{entry.version} {entry.is_current ? '(current)' : ''}
                      </span>
                    </div>
                  </div>
                  <div className="ds-sys-item__meta">{entry.summary}</div>
                  {(entry.highlights || []).length > 0 && (
                    <ul style={{ margin: '4px 0 0 18px', color: 'var(--text-secondary)', fontSize: 12 }}>
                      {entry.highlights.map((h, idx) => (
                        <li key={idx}>{h}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </Card>
        </>
      ) : null}
    </div>
  );
}
