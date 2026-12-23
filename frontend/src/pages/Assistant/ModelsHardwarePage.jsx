import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  HardDrive,
  RefreshCw,
  Server,
  X,
  Zap,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  fetchAIModelRecords,
  fetchHardwareProfile,
  fetchLocalEngines,
  fetchModelRecommendations,
  normalizeApiError,
  setOllamaModelMemoryState,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function ModelsHardwarePage() {
  const [hardware, setHardware] = useState(null);
  const [engines, setEngines] = useState([]);
  const [recs, setRecs] = useState([]);
  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  async function loadAll() {
    setRefreshing(true);
    setError(null);
    try {
      const [hw, eng, recList, modList] = await Promise.all([
        fetchHardwareProfile(),
        fetchLocalEngines(),
        fetchModelRecommendations(),
        fetchAIModelRecords(),
      ]);
      setHardware(hw);
      setEngines(eng || []);
      setRecs(recList || []);
      setModels(modList || []);
    } catch (e) {
      setError(normalizeApiError(e));
    } finally {
      setRefreshing(false);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchHardwareProfile(),
      fetchLocalEngines(),
      fetchModelRecommendations(),
      fetchAIModelRecords(),
    ])
      .then(([hw, eng, recList, modList]) => {
        if (!active) return;
        setHardware(hw);
        setEngines(eng || []);
        setRecs(recList || []);
        setModels(modList || []);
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

  async function handleToggleMemory(modelRec, load) {
    setError(null);
    setNotice(null);
    try {
      const res = await setOllamaModelMemoryState({
        provider_id: modelRec.provider_id,
        model_id: modelRec.model_id,
        load,
      });
      setNotice(`Model '${modelRec.model_id}': ${res.status}.`);
      setModels(await fetchAIModelRecords());
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  const ramAvailGb = hardware ? Math.round((hardware.ram_available_mb / 1024) * 10) / 10 : 0;
  const ramTotalGb = hardware ? Math.round((hardware.ram_total_mb / 1024) * 10) / 10 : 0;
  const ramUsedPct =
    ramTotalGb > 0 ? Math.min(100, Math.round(((ramTotalGb - ramAvailGb) / ramTotalGb) * 100)) : 0;

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Local AI Engines, Hardware &amp; Models</h1>
          <p className="ds-page-subtitle">
            Detect Ollama, LM Studio, and llama.cpp locally, inspect real CPU/RAM/GPU VRAM, and
            choose safe quantized models.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadAll} disabled={refreshing}>
          <RefreshCw size={13} className={refreshing ? 'ds-spin' : ''} />
          <span>{refreshing ? 'Probing...' : 'Refresh Hardware & Engines'}</span>
        </Button>
      </div>

      <AssistantNav />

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
        <LoadingSkeleton variant="cards" count={3} label="Probing local hardware and AI engines..." />
      ) : (
        <>
          {hardware && (
            <Card title="Detected System Hardware Profile">
              <div className="ds-ai-stats is-3col">
                <div className="ds-ai-stat is-info">
                  <div className="ds-ai-stat__top">
                    <span className="ds-ai-stat__label">CPU &amp; OS</span>
                    <span className="ds-ai-stat__icon" aria-hidden="true">
                      <Cpu size={15} />
                    </span>
                  </div>
                  <div className="ds-ai-stat__value">{hardware.cpu_cores_logical} Threads</div>
                  <div className="ds-ai-stat__sub">{hardware.os_name}</div>
                </div>

                <div className="ds-ai-stat">
                  <div className="ds-ai-stat__top">
                    <span className="ds-ai-stat__label">System RAM</span>
                    <span className="ds-ai-stat__icon" aria-hidden="true">
                      <HardDrive size={15} />
                    </span>
                  </div>
                  <div className="ds-ai-stat__value">
                    {ramAvailGb} / {ramTotalGb} GB
                  </div>
                  <div className="ds-ai-meter" aria-label={`${ramUsedPct}% RAM used`}>
                    <div
                      className={`ds-ai-meter__fill ${
                        ramUsedPct >= 85 ? 'is-err' : ramUsedPct >= 65 ? 'is-warn' : 'is-ok'
                      }`}
                      style={{ width: `${ramUsedPct}%` }}
                    />
                  </div>
                  <div className="ds-ai-stat__sub">
                    Available · Free Disk: {hardware.disk_free_gb} GB
                  </div>
                </div>

                <div className={`ds-ai-stat ${hardware.gpu_detected ? 'is-ok' : ''}`}>
                  <div className="ds-ai-stat__top">
                    <span className="ds-ai-stat__label">GPU / VRAM</span>
                    <span className="ds-ai-stat__icon" aria-hidden="true">
                      <Zap size={15} />
                    </span>
                  </div>
                  <div className="ds-ai-stat__value">
                    {hardware.gpu_detected
                      ? `${Math.round(((hardware.gpu_vram_total_mb || 0) / 1024) * 10) / 10} GB`
                      : 'CPU Only'}
                  </div>
                  <div className="ds-ai-stat__sub">
                    {hardware.gpu_name || 'No NVIDIA GPU detected'}
                  </div>
                </div>
              </div>

              {hardware.warnings?.length > 0 && (
                <div className="ds-ai-warn-stack">
                  {hardware.warnings.map((w, i) => (
                    <div key={i} className="ds-ai-banner is-warn">
                      <span className="ds-ai-banner__main">
                        <AlertTriangle size={14} />
                        <span>{w}</span>
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          <Card title="Detected Local AI Runtimes (Ollama / LM Studio / llama.cpp)">
            <div className="ds-ai-card-grid">
              {engines.map((eng) => {
                const statusClass = eng.reachable
                  ? 'is-ok'
                  : eng.running
                    ? 'is-warn'
                    : '';
                return (
                  <div key={eng.engine} className="ds-ai-provider-card">
                    <div className="ds-ai-provider-card__top">
                      <div>
                        <div className="ds-ai-provider-card__title">
                          <Server size={14} aria-hidden="true" />
                          <span>{eng.label}</span>
                        </div>
                        <div className="ds-ai-provider-card__url">{eng.default_url}</div>
                      </div>
                      <span className={`ds-ai-chip ${statusClass}`}>
                        <span className="ds-ai-dot" aria-hidden="true" />
                        {eng.reachable
                          ? 'reachable'
                          : eng.running
                            ? 'process running'
                            : 'not detected'}
                      </span>
                    </div>
                    <div className="ds-ai-provider-card__meta">
                      <span className="ds-ai-chip">Models: {eng.models?.length || 0}</span>
                      {eng.memory_mb != null && (
                        <span className="ds-ai-chip">RAM: {eng.memory_mb} MB</span>
                      )}
                    </div>
                    <p className="ds-ai-provider-card__notes">{eng.notes}</p>
                  </div>
                );
              })}
            </div>
          </Card>

          <Card
            title="Conservative Hardware-Aware Model Recommendations"
            subtitle="Downloads require explicit user command and initial internet once; no background auto-download."
          >
            <div className="ds-ai-table-scroll">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Model ID</th>
                    <th>Tier</th>
                    <th>Fit Mode</th>
                    <th>Est. Download</th>
                    <th>Hardware Guidance</th>
                  </tr>
                </thead>
                <tbody>
                  {recs.map((rec) => (
                    <tr key={rec.model_id} className="ds-ai-table-row">
                      <td className="mono">{rec.model_id}</td>
                      <td>{rec.tier}</td>
                      <td>
                        <Badge variant={rec.fit_mode === 'gpu_fit' ? 'success' : 'warning'}>
                          {rec.fit_mode}
                        </Badge>
                      </td>
                      <td className="mono">{rec.estimated_download_gb} GB</td>
                      <td>
                        <div>{rec.notes}</div>
                        {rec.warning && <div className="ds-muted-text">{rec.warning}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Discovered Provider Model Inventory">
            {models.length === 0 ? (
              <div className="ds-ai-empty">
                <p>
                  No models discovered yet. Run <strong>Test &amp; Discover Models</strong> in
                  Providers.
                </p>
              </div>
            ) : (
              <div className="ds-ai-table-scroll">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Type</th>
                      <th>Quantization</th>
                      <th>Size / Est. RAM</th>
                      <th>Memory State</th>
                    </tr>
                  </thead>
                  <tbody>
                    {models.map((m) => (
                      <tr key={m.id} className="ds-ai-table-row">
                        <td className="mono">{m.model_id}</td>
                        <td>
                          <span className={`ds-ai-chip ${m.is_local ? 'is-ok' : 'is-info'}`}>
                            {m.is_local ? 'Local Free' : 'Hosted'}
                          </span>
                        </td>
                        <td className="mono">{m.quantization || 'N/A'}</td>
                        <td className="mono">
                          {m.size_bytes
                            ? `${(m.size_bytes / 1024 ** 3).toFixed(2)} GB`
                            : 'Unknown'}{' '}
                          / {m.estimated_ram_mb ? `${m.estimated_ram_mb} MB` : 'Unknown'}
                        </td>
                        <td>
                          {m.is_local ? (
                            <Button
                              variant={m.is_loaded ? 'secondary' : 'primary'}
                              size="sm"
                              onClick={() => handleToggleMemory(m, !m.is_loaded)}
                            >
                              {m.is_loaded ? 'Unload RAM/VRAM' : 'Load Model'}
                            </Button>
                          ) : (
                            <span className="ds-muted-text">—</span>
                          )}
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
    </div>
  );
}
