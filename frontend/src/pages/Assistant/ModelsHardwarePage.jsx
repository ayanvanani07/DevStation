import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Download,
  Gauge,
  HardDrive,
  RefreshCw,
  Server,
  Sliders,
  Trash2,
  X,
  Zap,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  benchmarkAIModel,
  deleteAIModelRecord,
  fetchAIModelRecords,
  fetchAIProviders,
  fetchHardwareProfile,
  fetchLocalEngines,
  fetchModelRecommendations,
  normalizeApiError,
  pullOllamaModelStream,
  setOllamaModelMemoryState,
  tuneAIModel,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function ModelsHardwarePage() {
  const [hardware, setHardware] = useState(null);
  const [engines, setEngines] = useState([]);
  const [recs, setRecs] = useState([]);
  const [models, setModels] = useState([]);
  const [providers, setProviders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [busyModelKey, setBusyModelKey] = useState(null);
  const [pullForm, setPullForm] = useState({ provider_id: '', model_id: 'qwen2.5-coder:1.5b' });
  const [pullProgress, setPullProgress] = useState(null);
  const [tuningModel, setTuningModel] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const providersById = useMemo(() => {
    const map = {};
    providers.forEach((p) => {
      map[p.id] = p;
    });
    return map;
  }, [providers]);

  const ollamaProviders = useMemo(
    () => providers.filter((p) => p.provider_type === 'ollama'),
    [providers]
  );

  async function loadAll() {
    setRefreshing(true);
    setError(null);
    try {
      const [hw, eng, recList, modList, provList] = await Promise.all([
        fetchHardwareProfile(),
        fetchLocalEngines(),
        fetchModelRecommendations(),
        fetchAIModelRecords(),
        Promise.resolve(fetchAIProviders?.()).catch(() => []),
      ]);
      setHardware(hw);
      setEngines(eng || []);
      setRecs(recList || []);
      setModels(modList || []);
      setProviders(provList || []);
      const firstOllama = (provList || []).find((p) => p.provider_type === 'ollama');
      if (firstOllama) {
        setPullForm((prev) => ({ ...prev, provider_id: prev.provider_id || String(firstOllama.id) }));
      }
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
      Promise.resolve(fetchAIProviders?.()).catch(() => []),
    ])
      .then(([hw, eng, recList, modList, provList]) => {
        if (!active) return;
        setHardware(hw);
        setEngines(eng || []);
        setRecs(recList || []);
        setModels(modList || []);
        setProviders(provList || []);
        const firstOllama = (provList || []).find((p) => p.provider_type === 'ollama');
        if (firstOllama) {
          setPullForm((prev) => ({ ...prev, provider_id: String(firstOllama.id) }));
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
  }, []);

  async function handleToggleMemory(modelRec, load) {
    setError(null);
    setNotice(null);
    const key = `${modelRec.provider_id}:${modelRec.model_id}`;
    setBusyModelKey(key);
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
    } finally {
      setBusyModelKey(null);
    }
  }

  async function handlePullOllama(e) {
    e.preventDefault();
    if (!pullForm.provider_id || !pullForm.model_id.trim()) return;
    setError(null);
    setNotice(null);
    setPullProgress({ status: 'Starting pull...', completed: 0, total: 0 });
    try {
      await pullOllamaModelStream(Number(pullForm.provider_id), pullForm.model_id.trim(), {
        onEvent: (evt) => {
          if (evt.type === 'progress') {
            setPullProgress({
              status: evt.status || 'pulling',
              completed: Number(evt.completed || 0),
              total: Number(evt.total || 0),
            });
          } else if (evt.type === 'error') {
            setError(evt.message || 'Model pull failed');
          } else if (evt.type === 'done') {
            setNotice(`Downloaded '${pullForm.model_id.trim()}' into Ollama.`);
          }
        },
      });
      setModels(await fetchAIModelRecords());
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setPullProgress(null);
    }
  }

  async function handleBenchmark(m) {
    const key = `bench:${m.provider_id}:${m.model_id}`;
    setBusyModelKey(key);
    setError(null);
    try {
      const res = await benchmarkAIModel(m.provider_id, m.model_id);
      setNotice(`Benchmark ${m.model_id}: ${res.tokens_per_sec} tok/s (${res.latency_ms} ms)`);
      setModels(await fetchAIModelRecords());
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyModelKey(null);
    }
  }

  async function handleSaveTuning(e) {
    e.preventDefault();
    if (!tuningModel) return;
    setError(null);
    try {
      await tuneAIModel({
        provider_id: tuningModel.provider_id,
        model_id: tuningModel.model_id,
        num_ctx: tuningModel.num_ctx ? Number(tuningModel.num_ctx) : null,
        num_gpu: tuningModel.num_gpu !== '' ? Number(tuningModel.num_gpu) : null,
        keep_alive: tuningModel.keep_alive || null,
      });
      setNotice(`Saved Ollama tuning options for '${tuningModel.model_id}'.`);
      setTuningModel(null);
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
            Inspect live CPU/RAM/VRAM telemetry, benchmark speed cleanly, pull Ollama tags explicitly,
            and configure context/GPU layer options.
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
          <button type="button" className="ds-ai-banner__close" onClick={() => setError(null)} aria-label="Dismiss error">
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
          <button type="button" className="ds-ai-banner__close" onClick={() => setNotice(null)} aria-label="Dismiss notice">
            <X size={14} />
          </button>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Detecting hardware and local AI runtimes..." />
      ) : (
        <>
          {hardware && (
            <Card title="Hardware Profile">
              <div className="ds-ai-stats is-3col">
                <div className="ds-ai-stat">
                  <div className="ds-ai-stat__top">
                    <span className="ds-ai-stat__label">Processor &amp; OS</span>
                    <Cpu size={15} className="ds-ai-stat__icon" aria-hidden="true" />
                  </div>
                  <div className="ds-ai-stat__value">{hardware.cpu_cores_logical} threads</div>
                  <div className="ds-ai-stat__sub">{hardware.os_name}</div>
                </div>

                <div className="ds-ai-stat">
                  <div className="ds-ai-stat__top">
                    <span className="ds-ai-stat__label">Memory (RAM)</span>
                    <HardDrive size={15} className="ds-ai-stat__icon" aria-hidden="true" />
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
                    <Zap size={15} className="ds-ai-stat__icon" aria-hidden="true" />
                  </div>
                  <div className="ds-ai-stat__value">
                    {hardware.gpu_detected
                      ? `${Math.round(((hardware.gpu_vram_total_mb || 0) / 1024) * 10) / 10} GB`
                      : 'CPU Only'}
                  </div>
                  <div className="ds-ai-stat__sub">
                    {hardware.gpu_name || 'No dedicated GPU detected (CPU mode)'}
                    {hardware.gpu_vram_free_mb != null && ` · ${hardware.gpu_vram_free_mb} MB free`}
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
                const statusClass = eng.reachable ? 'is-ok' : eng.running ? 'is-warn' : '';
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
                        {eng.reachable ? 'Reachable' : eng.running ? 'Running' : 'Not detected'}
                      </span>
                    </div>
                    <div className="ds-ai-provider-card__meta">
                      <span className="ds-ai-chip mono">{eng.models?.length || 0} model(s)</span>
                      {eng.memory_mb != null && (
                        <span className="ds-ai-chip mono">RAM: {eng.memory_mb} MB</span>
                      )}
                      {eng.cli_path && <span className="ds-ai-chip is-ok">CLI Ready</span>}
                    </div>
                    <p className="ds-muted-text">{eng.notes}</p>
                  </div>
                );
              })}
            </div>
          </Card>

          {ollamaProviders.length > 0 && (
            <Card
              title="Pull Ollama Model (Explicit Download Only)"
              subtitle="Downloads happen only when you click Pull and remain blocked while Strict Offline Mode is enabled."
            >
              <form className="ds-ai-inline-form" onSubmit={handlePullOllama}>
                <label className="ds-field">
                  <span>Ollama Provider</span>
                  <select
                    className="ds-input"
                    value={pullForm.provider_id}
                    onChange={(e) => setPullForm((p) => ({ ...p, provider_id: e.target.value }))}
                  >
                    {ollamaProviders.map((op) => (
                      <option key={op.id} value={String(op.id)}>
                        {op.name} ({op.base_url})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="ds-field">
                  <span>Model Tag</span>
                  <input
                    className="ds-input mono"
                    value={pullForm.model_id}
                    onChange={(e) => setPullForm((p) => ({ ...p, model_id: e.target.value }))}
                    placeholder="qwen2.5-coder:1.5b"
                    required
                  />
                </label>
                <Button type="submit" variant="primary" size="sm" disabled={Boolean(pullProgress)}>
                  <Download size={13} />
                  <span>{pullProgress ? 'Pulling...' : 'Pull Model'}</span>
                </Button>
              </form>
              {pullProgress && (
                <div className="ds-ai-form-stack ds-ai-table-gap">
                  <span className="mono ds-muted-text">
                    {pullProgress.status}
                    {pullProgress.total > 0 &&
                      ` (${Math.round((pullProgress.completed / pullProgress.total) * 100)}%)`}
                  </span>
                  {pullProgress.total > 0 && (
                    <div className="ds-ai-meter">
                      <div
                        className="ds-ai-meter__fill is-ok"
                        style={{
                          width: `${Math.min(100, Math.round((pullProgress.completed / pullProgress.total) * 100))}%`,
                        }}
                      />
                    </div>
                  )}
                </div>
              )}
            </Card>
          )}

          <Card title="Hardware-Aware Local Model Recommendations">
            <div className="ds-ai-table-scroll">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Tier</th>
                    <th>Hardware Fit</th>
                    <th>Size</th>
                    <th>Guidance</th>
                  </tr>
                </thead>
                <tbody>
                  {recs.map((r) => (
                    <tr key={r.model_id} className="ds-ai-table-row">
                      <td className="mono">{r.model_id}</td>
                      <td>{r.tier}</td>
                      <td>
                        <Badge
                          variant={
                            r.fit_mode === 'gpu_fit'
                              ? 'success'
                              : r.fit_mode === 'partial_gpu_hybrid'
                                ? 'warning'
                                : 'neutral'
                          }
                        >
                          {r.fit_mode}
                        </Badge>
                      </td>
                      <td className="mono">{r.estimated_download_gb} GB</td>
                      <td>
                        <div>{r.notes}</div>
                        {r.warning && <div className="ds-muted-text">{r.warning}</div>}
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
                      <th>Quant / Size</th>
                      <th>Benchmark</th>
                      <th>Controls</th>
                    </tr>
                  </thead>
                  <tbody>
                    {models.map((m) => {
                      const ownerType = m.provider_type || providersById[m.provider_id]?.provider_type;
                      const isOllama = !ownerType || ownerType === 'ollama';
                      const key = `${m.provider_id}:${m.model_id}`;
                      const bench = m.last_benchmark_json;
                      return (
                        <tr key={m.id} className="ds-ai-table-row">
                          <td className="mono">{m.model_id}</td>
                          <td>
                            <span className={`ds-ai-chip ${m.is_local ? 'is-ok' : 'is-info'}`}>
                              {m.is_local ? `Local (${ownerType || 'local'})` : 'Hosted'}
                            </span>
                          </td>
                          <td className="mono">
                            {m.quantization || 'N/A'} ·{' '}
                            {m.size_bytes ? `${(m.size_bytes / 1024 ** 3).toFixed(2)} GB` : 'Unknown'}
                          </td>
                          <td className="mono">
                            {bench ? `${bench.tokens_per_sec} tok/s` : '—'}
                          </td>
                          <td>
                            <div className="ds-ai-table-actions">
                              {m.is_local && isOllama ? (
                                <Button
                                  variant={m.is_loaded ? 'secondary' : 'primary'}
                                  size="sm"
                                  disabled={busyModelKey === key}
                                  onClick={() => handleToggleMemory(m, !m.is_loaded)}
                                >
                                  {busyModelKey === key
                                    ? 'Working...'
                                    : m.is_loaded
                                      ? 'Unload RAM/VRAM'
                                      : 'Load Model'}
                                </Button>
                              ) : m.is_local ? (
                                <span className="ds-ai-chip">Engine-managed</span>
                              ) : null}
                              <Button
                                variant="secondary"
                                size="sm"
                                disabled={busyModelKey === `bench:${key}`}
                                onClick={() => handleBenchmark(m)}
                                title="Run real short speed test"
                              >
                                <Gauge size={12} />
                                <span>{busyModelKey === `bench:${key}` ? 'Testing...' : 'Benchmark'}</span>
                              </Button>
                              {isOllama && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() =>
                                    setTuningModel({
                                      provider_id: m.provider_id,
                                      model_id: m.model_id,
                                      num_ctx: m.tuning_json?.num_ctx ?? 4096,
                                      num_gpu: m.tuning_json?.num_gpu ?? '',
                                      keep_alive: m.tuning_json?.keep_alive ?? '5m',
                                    })
                                  }
                                  title="Configure context window & GPU layers"
                                >
                                  <Sliders size={12} />
                                </Button>
                              )}
                              {m.is_local && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  className="ds-ai-icon-btn is-danger"
                                  onClick={() => setDeleteTarget(m)}
                                  aria-label={`Delete model ${m.model_id}`}
                                >
                                  <Trash2 size={12} />
                                </Button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}

      <Modal
        open={Boolean(tuningModel)}
        title={`Tune ${tuningModel?.model_id || 'Model'}`}
        onClose={() => setTuningModel(null)}
        maxWidth={440}
      >
        {tuningModel && (
          <form className="ds-ai-form-stack" onSubmit={handleSaveTuning}>
            <label className="ds-field">
              <span>Context Length (`num_ctx`)</span>
              <input
                type="number"
                min={512}
                max={131072}
                className="ds-input mono"
                value={tuningModel.num_ctx}
                onChange={(e) => setTuningModel((p) => ({ ...p, num_ctx: e.target.value }))}
              />
            </label>
            <label className="ds-field">
              <span>GPU Offload Layers (`num_gpu`, blank = auto)</span>
              <input
                type="number"
                min={0}
                max={256}
                className="ds-input mono"
                value={tuningModel.num_gpu}
                onChange={(e) => setTuningModel((p) => ({ ...p, num_gpu: e.target.value }))}
              />
            </label>
            <label className="ds-field">
              <span>Keep Alive Duration</span>
              <input
                className="ds-input mono"
                value={tuningModel.keep_alive}
                onChange={(e) => setTuningModel((p) => ({ ...p, keep_alive: e.target.value }))}
                placeholder="5m or 0"
              />
            </label>
            <div className="ds-ai-btn-row">
              <Button type="button" variant="secondary" size="sm" onClick={() => setTuningModel(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm">
                Save Tuning
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Local Model?"
        message={`Remove '${deleteTarget?.model_id || ''}' from disk (Ollama) and local model inventory?`}
        confirmLabel="Delete Model"
        busy={busyModelKey === `del:${deleteTarget?.id}`}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          setError(null);
          setBusyModelKey(`del:${deleteTarget.id}`);
          try {
            await deleteAIModelRecord(deleteTarget.id);
            setModels((prev) => prev.filter((x) => x.id !== deleteTarget.id));
            setDeleteTarget(null);
          } catch (err) {
            setError(normalizeApiError(err));
          } finally {
            setBusyModelKey(null);
          }
        }}
      />
    </div>
  );
}
