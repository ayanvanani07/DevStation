import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Check,
  CheckCircle2,
  Coins,
  Lock,
  Pencil,
  PlugZap,
  Plus,
  Server,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  createAIProvider,
  deleteAIProvider,
  fetchAIProviders,
  fetchProviderTypes,
  normalizeApiError,
  testAIProvider,
  updateAIProvider,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function ProvidersPage() {
  const [providers, setProviders] = useState([]);
  const [types, setTypes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [testingId, setTestingId] = useState(null);
  const [busyActionId, setBusyActionId] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [editTarget, setEditTarget] = useState(null);

  const [form, setForm] = useState({
    name: '',
    provider_type: 'ollama',
    base_url: 'http://127.0.0.1:11434',
    api_key: '',
    default_model: '',
    is_default: true,
    is_free_tier: true,
  });

  const effectiveTypes = types.length > 0
    ? types
    : [
        { provider_type: 'ollama', label: 'Ollama (Local Free Engine)', is_local: true, default_base_url: 'http://127.0.0.1:11434' },
        { provider_type: 'lmstudio', label: 'LM Studio (Local Server)', is_local: true, default_base_url: 'http://127.0.0.1:1234/v1' },
        { provider_type: 'llamacpp', label: 'llama.cpp Server (Local)', is_local: true, default_base_url: 'http://127.0.0.1:8080/v1' },
        { provider_type: 'openai_compatible', label: 'OpenAI-Compatible Custom Endpoint', is_local: false, default_base_url: 'http://127.0.0.1:1234/v1' },
        { provider_type: 'groq', label: 'Groq (Optional Hosted Free-Tier Compatible)', is_local: false, default_base_url: 'https://api.groq.com/openai/v1' },
        { provider_type: 'openrouter', label: 'OpenRouter (Optional Hosted)', is_local: false, default_base_url: 'https://openrouter.ai/api/v1' },
        { provider_type: 'gemini', label: 'Google Gemini (Optional Hosted)', is_local: false, default_base_url: 'https://generativelanguage.googleapis.com/v1beta' },
        { provider_type: 'openai', label: 'OpenAI (Optional Paid)', is_local: false, default_base_url: 'https://api.openai.com/v1' },
        { provider_type: 'anthropic', label: 'Anthropic Claude (Optional Paid)', is_local: false, default_base_url: 'https://api.anthropic.com/v1' },
      ];

  useEffect(() => {
    let active = true;
    Promise.all([fetchAIProviders(), fetchProviderTypes().catch(() => [])])
      .then(([provList, typeList]) => {
        if (!active) return;
        setProviders(provList || []);
        setTypes(typeList || []);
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

  async function handleAddProvider(e) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await createAIProvider({
        name: form.name.trim(),
        provider_type: form.provider_type,
        base_url: form.base_url.trim() || null,
        api_key: form.api_key.trim() || null,
        default_model: form.default_model.trim() || null,
        is_default: form.is_default,
        is_free_tier: form.is_free_tier,
      });
      setProviders((prev) => [
        ...(created.is_default ? prev.map((p) => ({ ...p, is_default: false })) : prev),
        created,
      ]);
      setForm({
        name: '',
        provider_type: 'ollama',
        base_url: 'http://127.0.0.1:11434',
        api_key: '',
        default_model: '',
        is_default: false,
        is_free_tier: true,
      });
      setNotice(
        `Registered provider '${created.name}'. Click "Test & Discover Models" to verify.`
      );
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleTest(prov) {
    setTestingId(prov.id);
    setError(null);
    setNotice(null);
    try {
      const res = await testAIProvider(prov.id);
      const updated = await fetchAIProviders();
      setProviders(updated || []);
      if (res.connected) {
        setNotice(`${prov.name}: ${res.message}`);
      } else {
        setError(`${prov.name}: ${res.message}`);
      }
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setTestingId(null);
    }
  }

  async function handleAdjustPriority(prov, delta) {
    setError(null);
    const nextOrder = Math.max(1, (prov.priority_order || 100) + delta);
    try {
      await updateAIProvider(prov.id, { priority_order: nextOrder });
      setProviders(await fetchAIProviders());
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editTarget) return;
    setError(null);
    setBusyActionId(editTarget.id);
    try {
      const pricingPayload = editTarget.is_local
        ? {}
        : {
            ...(editTarget.inputPer1m !== '' ? { input_per_1m: Number(editTarget.inputPer1m) } : {}),
            ...(editTarget.outputPer1m !== '' ? { output_per_1m: Number(editTarget.outputPer1m) } : {}),
          };
      const payload = {
        name: editTarget.name.trim(),
        base_url: editTarget.base_url.trim(),
        default_model: editTarget.default_model.trim() || null,
        priority_order: Number(editTarget.priority_order || 100),
        is_free_tier: editTarget.is_free_tier,
        pricing_json: pricingPayload,
      };
      if (editTarget.newApiKey && editTarget.newApiKey.trim()) {
        payload.api_key = editTarget.newApiKey.trim();
      }
      await updateAIProvider(editTarget.id, payload);
      setProviders(await fetchAIProviders());
      setEditTarget(null);
      setNotice(`Updated provider '${payload.name}'.`);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBusyActionId(null);
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Providers &amp; Models</h1>
          <p className="ds-page-subtitle">
            Register local runtimes (Ollama, LM Studio, llama.cpp) and optional API providers. API
            keys are encrypted via Windows DPAPI and never returned cleanly.
          </p>
        </div>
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

      <Card title="Register AI Provider">
        <form className="ds-ai-form-stack" onSubmit={handleAddProvider}>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Display Name</span>
              <input
                className="ds-input"
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                placeholder="e.g. Local Ollama"
                required
              />
            </label>
            <label className="ds-field">
              <span>Provider Adapter</span>
              <select
                className="ds-input"
                value={form.provider_type}
                onChange={(e) => {
                  const pt = e.target.value;
                  const meta = effectiveTypes.find((t) => t.provider_type === pt);
                  setForm((p) => ({
                    ...p,
                    provider_type: pt,
                    base_url: meta?.default_base_url || '',
                    is_free_tier: Boolean(meta?.is_local || meta?.is_free_local),
                  }));
                }}
              >
                {effectiveTypes.map((t) => (
                  <option key={t.provider_type} value={t.provider_type}>
                    {t.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="ds-field">
              <span>Base URL</span>
              <input
                className="ds-input mono"
                value={form.base_url}
                onChange={(e) => setForm((p) => ({ ...p, base_url: e.target.value }))}
              />
            </label>
          </div>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span className="ds-ai-field-label-row">
                <span>API Key (blank for local Ollama)</span>
                <span className="ds-ai-chip is-ok">
                  <Lock size={10} aria-hidden="true" />
                  DPAPI Vault
                </span>
              </span>
              <input
                type="password"
                className="ds-input mono"
                value={form.api_key}
                onChange={(e) => setForm((p) => ({ ...p, api_key: e.target.value }))}
                placeholder="Never exposed after saving"
              />
            </label>
            <label className="ds-field">
              <span>Default Model (optional before test)</span>
              <input
                className="ds-input mono"
                value={form.default_model}
                onChange={(e) => setForm((p) => ({ ...p, default_model: e.target.value }))}
                placeholder="llama3.2 / gpt-4o / claude-sonnet-4"
              />
            </label>
          </div>

          <div className="ds-ai-toggle-grid">
            <label className={`ds-ai-toggle-card ${form.is_default ? 'is-active' : ''}`}>
              <input
                type="checkbox"
                checked={form.is_default}
                onChange={(e) => setForm((p) => ({ ...p, is_default: e.target.checked }))}
              />
              <span className="ds-ai-toggle-card__copy">
                <span className="ds-ai-toggle-card__title">Set as default AI provider</span>
                <span className="ds-ai-toggle-card__desc">
                  Automatically pre-select this adapter in new AI Assistant chats.
                </span>
              </span>
            </label>

            <label className={`ds-ai-toggle-card ${form.is_free_tier ? 'is-active' : ''}`}>
              <input
                type="checkbox"
                checked={form.is_free_tier}
                onChange={(e) => setForm((p) => ({ ...p, is_free_tier: e.target.checked }))}
              />
              <span className="ds-ai-toggle-card__copy">
                <span className="ds-ai-toggle-card__title">Free / Zero-Cost Tier Eligible</span>
                <span className="ds-ai-toggle-card__desc">
                  Allow local-first auto-fallback onto this endpoint (paid APIs stay opt-in).
                </span>
              </span>
            </label>
          </div>

          <div className="ds-ai-btn-row">
            <Button type="submit" variant="primary" size="sm">
              <Plus size={14} />
              <span>Add Provider</span>
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="cards" count={2} label="Loading configured AI providers..." />
      ) : providers.length === 0 ? (
        <div className="ds-ai-empty">
          <span className="ds-ai-empty__icon" aria-hidden="true">
            <Server size={20} />
          </span>
          <p>No AI providers configured yet. Add Ollama or an API provider above.</p>
        </div>
      ) : (
        <div className="ds-ai-card-grid">
          {providers.map((prov) => {
            const statusClass =
              prov.status === 'connected' ? 'is-ok' : prov.status === 'error' ? 'is-err' : '';
            const hasPricing =
              prov.pricing_json?.input_per_1m != null || prov.pricing_json?.output_per_1m != null;
            return (
              <div
                key={prov.id}
                className={`ds-ai-provider-card ${prov.is_default ? 'is-default' : ''}`}
              >
                <div className="ds-ai-provider-card__top">
                  <div>
                    <div className="ds-ai-provider-card__title">
                      <span>{prov.name}</span>
                      {prov.is_default && <Badge variant="active">Default</Badge>}
                    </div>
                    <div className="ds-ai-provider-card__url">
                      {prov.provider_type} · {prov.base_url}
                    </div>
                  </div>
                  <span className={`ds-ai-chip ${statusClass}`}>
                    <span className="ds-ai-dot" aria-hidden="true" />
                    {prov.status}
                  </span>
                </div>

                <div className="ds-ai-provider-card__meta">
                  <span className={`ds-ai-chip ${prov.is_local ? 'is-ok' : 'is-info'}`}>
                    {prov.is_local
                      ? 'Zero-cost Local'
                      : prov.is_free_tier
                        ? 'Free-Tier Marked'
                        : 'External API'}
                  </span>
                  <span className={`ds-ai-chip ${prov.api_key_configured ? 'is-ok' : ''}`}>
                    {prov.api_key_configured ? (
                      <>
                        <Lock size={10} aria-hidden="true" />
                        DPAPI Encrypted
                      </>
                    ) : (
                      'No Key'
                    )}
                  </span>
                  <span className="ds-ai-chip">
                    Priority {prov.priority_order} · {prov.available_models?.length || 0} model(s)
                  </span>
                  {hasPricing && (
                    <span className="ds-ai-chip mono">
                      <Coins size={10} />
                      ${prov.pricing_json.input_per_1m ?? 0}/${prov.pricing_json.output_per_1m ?? 0} per 1M
                    </span>
                  )}
                </div>

                {prov.last_error && <div className="ds-ai-banner is-error">{prov.last_error}</div>}

                <div className="ds-ai-provider-card__actions">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => handleTest(prov)}
                    disabled={testingId === prov.id}
                  >
                    <PlugZap size={12} />
                    <span>{testingId === prov.id ? 'Testing...' : 'Test & Discover Models'}</span>
                  </Button>
                  <div className="ds-ai-btn-row">
                    {!prov.is_default && (
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busyActionId === prov.id}
                        onClick={async () => {
                          setError(null);
                          setNotice(null);
                          setBusyActionId(prov.id);
                          try {
                            await updateAIProvider(prov.id, { is_default: true });
                            setProviders(await fetchAIProviders());
                            setNotice(`Set '${prov.name}' as default AI provider.`);
                          } catch (err) {
                            setError(normalizeApiError(err));
                          } finally {
                            setBusyActionId(null);
                          }
                        }}
                      >
                        <Check size={12} />
                        <span>Make Default</span>
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleAdjustPriority(prov, -10)}
                      title="Increase priority"
                    >
                      <ArrowUp size={12} />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleAdjustPriority(prov, 10)}
                      title="Decrease priority"
                    >
                      <ArrowDown size={12} />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        setEditTarget({
                          ...prov,
                          newApiKey: '',
                          inputPer1m: prov.pricing_json?.input_per_1m ?? '',
                          outputPer1m: prov.pricing_json?.output_per_1m ?? '',
                        })
                      }
                      title="Edit provider & pricing"
                    >
                      <Pencil size={12} />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="ds-ai-icon-btn is-danger"
                      onClick={() => setDeleteTarget(prov)}
                      aria-label={`Delete provider ${prov.name}`}
                      title="Delete provider"
                    >
                      <Trash2 size={13} />
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Modal
        open={Boolean(editTarget)}
        title={`Edit Provider · ${editTarget?.name || ''}`}
        onClose={() => setEditTarget(null)}
        maxWidth={500}
      >
        {editTarget && (
          <form className="ds-ai-form-stack" onSubmit={handleSaveEdit}>
            <label className="ds-field">
              <span>Name</span>
              <input
                className="ds-input"
                value={editTarget.name}
                onChange={(e) => setEditTarget((p) => ({ ...p, name: e.target.value }))}
                required
              />
            </label>
            <label className="ds-field">
              <span>Base URL</span>
              <input
                className="ds-input mono"
                value={editTarget.base_url}
                onChange={(e) => setEditTarget((p) => ({ ...p, base_url: e.target.value }))}
                required
              />
            </label>
            <div className="ds-ai-form-grid-2">
              <label className="ds-field">
                <span>Default Model</span>
                <input
                  className="ds-input mono"
                  value={editTarget.default_model || ''}
                  onChange={(e) => setEditTarget((p) => ({ ...p, default_model: e.target.value }))}
                />
              </label>
              <label className="ds-field">
                <span>Priority (lower runs earlier)</span>
                <input
                  type="number"
                  min={1}
                  max={1000}
                  className="ds-input mono"
                  value={editTarget.priority_order}
                  onChange={(e) => setEditTarget((p) => ({ ...p, priority_order: e.target.value }))}
                />
              </label>
            </div>
            {!editTarget.is_local && (
              <div className="ds-ai-form-grid-2">
                <label className="ds-field">
                  <span>Input Price ($ / 1M tokens)</span>
                  <input
                    type="number"
                    step="0.001"
                    min={0}
                    className="ds-input mono"
                    value={editTarget.inputPer1m}
                    onChange={(e) => setEditTarget((p) => ({ ...p, inputPer1m: e.target.value }))}
                    placeholder="e.g. 0.15"
                  />
                </label>
                <label className="ds-field">
                  <span>Output Price ($ / 1M tokens)</span>
                  <input
                    type="number"
                    step="0.001"
                    min={0}
                    className="ds-input mono"
                    value={editTarget.outputPer1m}
                    onChange={(e) => setEditTarget((p) => ({ ...p, outputPer1m: e.target.value }))}
                    placeholder="e.g. 0.60"
                  />
                </label>
              </div>
            )}
            <label className="ds-field">
              <span>Rotate API Key (leave blank to keep existing key)</span>
              <input
                type="password"
                className="ds-input mono"
                value={editTarget.newApiKey}
                onChange={(e) => setEditTarget((p) => ({ ...p, newApiKey: e.target.value }))}
                placeholder="Optional new API key"
              />
            </label>
            <div className="ds-ai-btn-row">
              <Button type="button" variant="secondary" size="sm" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={busyActionId === editTarget.id}>
                Save Provider
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete AI Provider?"
        message={`Remove "${deleteTarget?.name || ''}" and delete its stored DPAPI secret?`}
        confirmLabel="Delete Provider"
        busy={busyActionId === deleteTarget?.id}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          setError(null);
          setBusyActionId(deleteTarget.id);
          try {
            await deleteAIProvider(deleteTarget.id);
            setProviders((prev) => prev.filter((p) => p.id !== deleteTarget.id));
            setDeleteTarget(null);
          } catch (err) {
            setError(normalizeApiError(err));
          } finally {
            setBusyActionId(null);
          }
        }}
      />
    </div>
  );
}
