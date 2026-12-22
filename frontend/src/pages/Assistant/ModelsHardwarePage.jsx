import { Cpu, HardDrive, RefreshCw, Zap } from 'lucide-react';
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
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  async function loadAll() {
    setError(null);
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

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Local AI Engines, Hardware &amp; Models</h1>
          <p className="ds-page-subtitle">
            Detect Ollama, LM Studio, and llama.cpp locally, inspect real CPU/RAM/GPU VRAM, and choose safe quantized models.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => loadAll().catch((e) => setError(normalizeApiError(e)))}>
          <RefreshCw size={13} /> Refresh Hardware &amp; Engines
        </Button>
      </div>

      <AssistantNav />

      {error && <div className="ds-banner ds-banner--error" role="alert">{error}</div>}
      {notice && <div className="ds-banner ds-banner--info" role="status">{notice}</div>}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Probing local hardware and AI engines..." />
      ) : (
        <>
          {hardware && (
            <Card title="Detected System Hardware Profile">
              <div className="ds-servers-summary">
                <Card>
                  <div className="ds-stat-label"><Cpu size={13} /> CPU &amp; OS</div>
                  <div className="ds-stat-value">{hardware.cpu_cores_logical} Threads</div>
                  <div className="ds-muted-text">{hardware.os_name}</div>
                </Card>
                <Card>
                  <div className="ds-stat-label"><HardDrive size={13} /> System RAM</div>
                  <div className="ds-stat-value">{Math.round(hardware.ram_available_mb / 1024 * 10) / 10} / {Math.round(hardware.ram_total_mb / 1024 * 10) / 10} GB</div>
                  <div className="ds-muted-text">Free Disk: {hardware.disk_free_gb} GB</div>
                </Card>
                <Card>
                  <div className="ds-stat-label"><Zap size={13} /> GPU / VRAM</div>
                  <div className="ds-stat-value">
                    {hardware.gpu_detected ? `${Math.round((hardware.gpu_vram_total_mb || 0) / 1024 * 10) / 10} GB` : 'CPU Only'}
                  </div>
                  <div className="ds-muted-text">{hardware.gpu_name || 'No NVIDIA GPU detected'}</div>
                </Card>
              </div>
              {hardware.warnings?.map((w, i) => (
                <div key={i} className="ds-banner ds-banner--warn" style={{ marginTop: 10 }}>{w}</div>
              ))}
            </Card>
          )}

          <Card title="Detected Local AI Runtimes (Ollama / LM Studio / llama.cpp)">
            <div className="ds-servers-grid">
              {engines.map((eng) => (
                <Card key={eng.engine} className="ds-server-card">
                  <div className="ds-server-card__top">
                    <div>
                      <strong className="ds-server-card__title">{eng.label}</strong>
                      <div className="ds-muted-text mono">{eng.default_url}</div>
                    </div>
                    <Badge variant={eng.reachable ? 'success' : eng.running ? 'warning' : 'neutral'}>
                      {eng.reachable ? 'reachable' : eng.running ? 'process running' : 'not detected'}
                    </Badge>
                  </div>
                  <div className="ds-server-card__meta">
                    <span>Models: {eng.models?.length || 0}</span>
                    {eng.memory_mb != null && <span>RAM: {eng.memory_mb} MB</span>}
                  </div>
                  <p className="ds-muted-text">{eng.notes}</p>
                </Card>
              ))}
            </div>
          </Card>

          <Card title="Conservative Hardware-Aware Model Recommendations" subtitle="Downloads require explicit user command and initial internet once; no background auto-download.">
            <div className="ds-table-wrap">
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
                    <tr key={rec.model_id}>
                      <td className="mono">{rec.model_id}</td>
                      <td>{rec.tier}</td>
                      <td><Badge variant={rec.fit_mode === 'gpu_fit' ? 'success' : 'warning'}>{rec.fit_mode}</Badge></td>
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
              <p className="ds-muted-text">No models discovered yet. Run Test &amp; Discover Models in Providers.</p>
            ) : (
              <div className="ds-table-wrap">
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
                      <tr key={m.id}>
                        <td className="mono">{m.model_id}</td>
                        <td><Badge variant={m.is_local ? 'success' : 'neutral'}>{m.is_local ? 'Local Free' : 'Hosted'}</Badge></td>
                        <td className="mono">{m.quantization || 'N/A'}</td>
                        <td className="mono">
                          {m.size_bytes ? `${(m.size_bytes / (1024 ** 3)).toFixed(2)} GB` : 'Unknown'} / {m.estimated_ram_mb ? `${m.estimated_ram_mb} MB` : 'Unknown'}
                        </td>
                        <td>
                          {m.is_local && (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => handleToggleMemory(m, !m.is_loaded)}
                            >
                              {m.is_loaded ? 'Unload RAM/VRAM' : 'Load Model'}
                            </Button>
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
