import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, RefreshCw, Shield, Terminal } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { systemIntelligenceService } from '../../services/systemIntelligenceService';
import { SystemNav } from './SystemNav';
import './System.css';

export function SystemOverviewPage({ agentState }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const payload = await systemIntelligenceService.getPlatform();
      setData(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect system platform.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    systemIntelligenceService
      .getPlatform()
      .then((payload) => {
        if (!active) return;
        setData(payload);
        setError('');
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to inspect system platform.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const plat = data?.platform;
  const priv = data?.privileges;
  const summary = data?.summary;
  const compat = agentState?.compatibility;

  return (
    <div className="ds-sys-page">
      <div className="ds-sys-header">
        <div>
          <h1 className="ds-sys-title">Universal System Intelligence</h1>
          <p className="ds-sys-subtitle">
            Host architecture, platform adapters, privilege posture, and honest capability readiness.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={loading}>
          <RefreshCw size={14} />
          <span>{loading ? 'Inspecting...' : 'Refresh Inspection'}</span>
        </Button>
      </div>

      <SystemNav />

      {error && (
        <div className="ds-sys-banner is-warn" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {compat && (
        <div className={`ds-sys-banner ${compat.compatible ? '' : 'is-warn'}`}>
          <CheckCircle2 size={16} aria-hidden="true" />
          <div>
            <strong>Handshake Status ({compat.severity}):</strong> Agent v{compat.agent_version} · API v
            {compat.api_version} · Schema {compat.schema_version} (head {compat.schema_head}) —{' '}
            {compat.recommended_action}
          </div>
        </div>
      )}

      {loading && !data ? (
        <LoadingSkeleton variant="card" lines={5} />
      ) : data ? (
        <>
          <div className="ds-sys-stat-row">
            <div className="ds-sys-stat">
              <span className="ds-sys-stat__label">Active Platform</span>
              <span className="ds-sys-stat__value">{plat?.distro_name || plat?.os_name}</span>
            </div>
            <div className="ds-sys-stat">
              <span className="ds-sys-stat__label">Architecture</span>
              <span className="ds-sys-stat__value mono">
                {plat?.architecture} ({plat?.cpu_logical_cores} threads)
              </span>
            </div>
            <div className="ds-sys-stat">
              <span className="ds-sys-stat__label">Privilege Posture</span>
              <span className="ds-sys-stat__value">{priv?.privilege_level}</span>
            </div>
            <div className="ds-sys-stat">
              <span className="ds-sys-stat__label">Capabilities Ready</span>
              <span className="ds-sys-stat__value">
                {summary?.available ?? 0} / {summary?.total ?? 0}
              </span>
            </div>
          </div>

          <div className="ds-sys-grid-2">
            <Card title="Host Environment & Kernel" subtitle={`Active adapter: ${data.active_adapter_id}`}>
              <div className="ds-sys-kv-list">
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Platform Family</span>
                  <span className="ds-sys-kv__val">{plat?.platform_family}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">OS Version / Build</span>
                  <span className="ds-sys-kv__val">
                    {plat?.os_version} {plat?.os_build ? `(Build ${plat.os_build})` : ''}
                  </span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Hostname</span>
                  <span className="ds-sys-kv__val">{plat?.hostname}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Python Runtime</span>
                  <span className="ds-sys-kv__val">{plat?.python_version}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Display / Subsystem</span>
                  <span className="ds-sys-kv__val">
                    {plat?.display_server || 'headless'} · WSL {plat?.wsl_available ? 'detected' : 'not detected'}
                  </span>
                </div>
              </div>
            </Card>

            <Card
              title="Privilege & Authorization Model"
              subtitle={`Mechanism: ${priv?.elevation_mechanism || 'unknown'}`}
            >
              <div className="ds-sys-kv-list">
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Current Process Mode</span>
                  <Badge>{priv?.is_elevated ? 'Elevated' : 'Standard User'}</Badge>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Runtime Details</span>
                  <span className="ds-sys-kv__val">{priv?.details}</span>
                </div>
                <div className="ds-sys-kv">
                  <span className="ds-sys-kv__label">Host Runtime Verified</span>
                  <span className="ds-sys-kv__val">{plat?.runtime_verified_host ? 'Yes' : 'No'}</span>
                </div>
              </div>
              {(priv?.warnings || []).length > 0 && (
                <div className="ds-sys-banner is-warn" style={{ marginTop: 12 }}>
                  <Shield size={15} aria-hidden="true" />
                  <span>{priv.warnings.join(' ')}</span>
                </div>
              )}
            </Card>
          </div>

          <Card
            title="Registered Platform Adapters"
            subtitle="Modular OS adapters cleanly isolate OS behaviors and never claim unverified runtime support."
          >
            <div className="ds-sys-grid-3">
              {(data.adapters || []).map((adapter) => (
                <div className="ds-sys-item" key={adapter.adapter_id}>
                  <div className="ds-sys-item__head">
                    <span className="ds-sys-item__title">{adapter.display_name}</span>
                    <span
                      className={`ds-sys-state ${
                        adapter.runtime_verified_on_host
                          ? 'is-supported'
                          : adapter.active_on_host
                            ? 'is-degraded'
                            : ''
                      }`}
                    >
                      {adapter.verification_status}
                    </span>
                  </div>
                  <div className="ds-sys-item__meta mono">
                    {adapter.adapter_id} · family={adapter.platform_family} · v{adapter.adapter_version}
                  </div>
                  <div className="ds-sys-item__meta">{adapter.notes}</div>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Architecture Compliance Note">
            <div className="ds-sys-banner">
              <Terminal size={15} aria-hidden="true" />
              <span>
                DevStation executes natively as a non-elevated user process and evaluates OS capabilities from actual host
                inspection. Unimplemented non-host OS capabilities remain labeled contract-only until validated on native
                macOS/Linux runners.
              </span>
            </div>
          </Card>
        </>
      ) : null}
    </div>
  );
}
