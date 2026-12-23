import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Lock,
  PlugZap,
  Plus,
  Server,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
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
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const [form, setForm] = useState({
    name: '',
    provider_type: 'ollama',
    base_url: 'http://127.0.0.1:11434',
    api_key: '',
    default_model: '',
    is_default: true,
  });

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
      });
      setProviders((prev) => [...prev, created]);
      setForm({
        name: '',
        provider_type: 'ollama',
        base_url: 'http://127.0.0.1:11434',
        api_key: '',
        default_model: '',
        is_default: false,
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

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Providers &amp; Models</h1>
          <p className="ds-page-subtitle">
            Connect local Ollama or external providers (OpenAI, Anthropic, Gemini,
            OpenAI-compatible). Keys are encrypted via Windows DPAPI and never shown after saving.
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
                  const meta = types.find((t) => t.provider_type === pt);
                  setForm((p) => ({
                    ...p,
                    provider_type: pt,
                    base_url: meta?.default_base_url || '',
                  }));
                }}
              >
                <option value="ollama">Ollama (Local Free Engine)</option>
                <option value="lmstudio">LM Studio (Local Server)</option>
                <option value="llamacpp">llama.cpp Server (Local)</option>
                <option value="openai_compatible">OpenAI-Compatible Endpoint</option>
                <option value="groq">Groq (Optional Hosted)</option>
                <option value="openrouter">OpenRouter (Optional Hosted)</option>
                <option value="gemini">Google Gemini (Optional Hosted)</option>
                <option value="openai">OpenAI (Optional Paid)</option>
                <option value="anthropic">Anthropic Claude (Optional Paid)</option>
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
              prov.status === 'connected'
                ? 'is-ok'
                : prov.status === 'error'
                  ? 'is-err'
                  : '';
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
                    {prov.available_models?.length || 0} model(s)
                  </span>
                </div>

                {prov.last_error && (
                  <div className="ds-ai-banner is-error">{prov.last_error}</div>
                )}

                <div className="ds-ai-provider-card__actions">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => handleTest(prov)}
                    disabled={testingId === prov.id}
                  >
                    <PlugZap size={12} />
                    <span>
                      {testingId === prov.id ? 'Testing...' : 'Test & Discover Models'}
                    </span>
                  </Button>
                  {!prov.is_default && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={async () => {
                        await updateAIProvider(prov.id, { is_default: true });
                        setProviders(await fetchAIProviders());
                      }}
                    >
                      <Check size={12} />
                      <span>Make Default</span>
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    className="ds-ai-provider-card__delete"
                    onClick={() => setDeleteTarget(prov)}
                    aria-label={`Delete provider ${prov.name}`}
                    title="Delete provider"
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete AI Provider?"
        message={`Remove "${deleteTarget?.name || ''}" and delete its stored DPAPI secret?`}
        confirmLabel="Delete Provider"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          await deleteAIProvider(deleteTarget.id);
          setProviders((prev) => prev.filter((p) => p.id !== deleteTarget.id));
          setDeleteTarget(null);
        }}
      />
    </div>
  );
}
