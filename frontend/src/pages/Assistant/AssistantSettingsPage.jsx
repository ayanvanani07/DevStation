import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  fetchAIModels,
  fetchAIProviders,
  fetchAISettings,
  normalizeApiError,
  testAIRedaction,
  updateAISettings,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

const ROUTING_ROLES = [
  { id: 'general', label: 'General Chat' },
  { id: 'code', label: 'Code Authoring' },
  { id: 'debug', label: 'Debug & Traces' },
  { id: 'review', label: 'Code Review' },
  { id: 'docs', label: 'Documentation' },
  { id: 'testing', label: 'Tests & QA' },
];

function normalizeFormSnapshot(s) {
  if (!s) return '';
  return JSON.stringify({
    enabled: Boolean(s.enabled),
    temperature: Number(s.temperature),
    max_tokens: Number(s.max_tokens),
    timeout_seconds: Number(s.timeout_seconds),
    stream_enabled: Boolean(s.stream_enabled),
    allow_external_providers: Boolean(s.allow_external_providers),
    allow_project_context: Boolean(s.allow_project_context),
    redact_secrets: Boolean(s.redact_secrets),
    max_context_chars: Number(s.max_context_chars),
    retention_days: Number(s.retention_days),
    monthly_token_limit: Number(s.monthly_token_limit || 0),
    default_execution_mode: s.default_execution_mode || 'assist',
    explanation_level: s.explanation_level || 'intermediate',
    offline_mode: Boolean(s.offline_mode),
    fallback_enabled: Boolean(s.fallback_enabled ?? true),
    aiignore_enabled: Boolean(s.aiignore_enabled ?? true),
    system_prompt_prefix: s.system_prompt_prefix || '',
    role_routes_json: s.role_routes_json || {},
    redaction_patterns_json: s.redaction_patterns_json || [],
  });
}

function validateNumericBounds(s) {
  const errors = {};
  const temp = Number(s.temperature);
  if (Number.isNaN(temp) || temp < 0 || temp > 2) errors.temperature = 'Must be between 0 and 2.';
  const maxTok = Number(s.max_tokens);
  if (!Number.isInteger(maxTok) || maxTok < 64 || maxTok > 32768) {
    errors.max_tokens = 'Must be an integer from 64 to 32768.';
  }
  const tout = Number(s.timeout_seconds);
  if (Number.isNaN(tout) || tout < 5 || tout > 180) {
    errors.timeout_seconds = 'Must be between 5 and 180 seconds.';
  }
  const maxCtx = Number(s.max_context_chars);
  if (!Number.isInteger(maxCtx) || maxCtx < 1000 || maxCtx > 200000) {
    errors.max_context_chars = 'Must be between 1,000 and 200,000.';
  }
  const ret = Number(s.retention_days);
  if (!Number.isInteger(ret) || ret < 1 || ret > 3650) {
    errors.retention_days = 'Must be between 1 and 3650 days.';
  }
  const limit = Number(s.monthly_token_limit ?? 0);
  if (!Number.isInteger(limit) || limit < 0) {
    errors.monthly_token_limit = 'Must be 0 or a positive integer.';
  }
  return errors;
}

export function AssistantSettingsPage() {
  const [settings, setSettings] = useState(null);
  const [savedSnapshot, setSavedSnapshot] = useState(null);
  const [providers, setProviders] = useState([]);
  const [models, setModels] = useState([]);
  const [newRule, setNewRule] = useState({ label: '', pattern: '' });
  const [sampleSecretText, setSampleSecretText] = useState('TOKEN=sk-test-1234567890abcdef123456');
  const [redactionResult, setRedactionResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAISettings(),
      Promise.resolve(fetchAIProviders?.()).catch(() => []),
      Promise.resolve(fetchAIModels?.()).catch(() => []),
    ])
      .then(([data, provs, mods]) => {
        if (!active) return;
        setSettings(data);
        setSavedSnapshot(data);
        setProviders(provs || []);
        setModels(mods || []);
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

  const isDirty = useMemo(() => {
    if (!settings || !savedSnapshot) return false;
    return normalizeFormSnapshot(settings) !== normalizeFormSnapshot(savedSnapshot);
  }, [settings, savedSnapshot]);

  const fieldErrors = useMemo(() => (settings ? validateNumericBounds(settings) : {}), [settings]);
  const hasFieldErrors = Object.keys(fieldErrors).length > 0;

  useEffect(() => {
    if (!isDirty) return undefined;
    const onBeforeUnload = (e) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', onBeforeUnload);
    return () => window.removeEventListener('beforeunload', onBeforeUnload);
  }, [isDirty]);

  async function handleSave(e) {
    e.preventDefault();
    if (!settings) return;
    if (hasFieldErrors) {
      setError('Fix the highlighted numeric validation errors before saving.');
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateAISettings({
        enabled: settings.enabled,
        temperature: Number(settings.temperature),
        max_tokens: Number(settings.max_tokens),
        timeout_seconds: Number(settings.timeout_seconds),
        stream_enabled: settings.stream_enabled,
        allow_external_providers: settings.offline_mode ? false : settings.allow_external_providers,
        allow_project_context: settings.allow_project_context,
        redact_secrets: settings.redact_secrets,
        max_context_chars: Number(settings.max_context_chars),
        retention_days: Number(settings.retention_days),
        monthly_token_limit: settings.monthly_token_limit ? Number(settings.monthly_token_limit) : 0,
        default_execution_mode: settings.default_execution_mode,
        explanation_level: settings.explanation_level,
        offline_mode: settings.offline_mode,
        fallback_enabled: settings.fallback_enabled,
        aiignore_enabled: settings.aiignore_enabled ?? true,
        system_prompt_prefix: settings.system_prompt_prefix || null,
        role_routes_json: settings.role_routes_json || {},
        redaction_patterns_json: settings.redaction_patterns_json || [],
      });
      setSettings(updated);
      setSavedSnapshot(updated);
      setNotice('AI Assistant preferences saved.');
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setSaving(false);
    }
  }

  function updateRoleRoute(roleId, field, value) {
    setSettings((prev) => {
      const routes = { ...(prev.role_routes_json || {}) };
      const current = { ...(routes[roleId] || {}) };
      current[field] = value;
      routes[roleId] = current;
      return { ...prev, role_routes_json: routes };
    });
  }

  function addCustomRedactionPattern() {
    if (!newRule.label.trim() || !newRule.pattern.trim()) return;
    setSettings((prev) => ({
      ...prev,
      redaction_patterns_json: [
        ...(prev.redaction_patterns_json || []),
        { label: newRule.label.trim(), pattern: newRule.pattern.trim() },
      ],
    }));
    setNewRule({ label: '', pattern: '' });
  }

  async function handleTestRedaction() {
    if (!sampleSecretText.trim()) return;
    setError(null);
    try {
      const res = await testAIRedaction(
        sampleSecretText,
        settings?.redaction_patterns_json || []
      );
      setRedactionResult(res);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Settings &amp; Privacy</h1>
          <p className="ds-page-subtitle">
            Control network boundaries, per-role model routing, custom system rules, `.aiignore`
            privacy exclusion, and secret redaction.
          </p>
        </div>
      </div>

      <AssistantNav settings={settings} />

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
        <div className="ds-ai-banner is-success" role="status">
          <span className="ds-ai-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
          </span>
          <button type="button" className="ds-ai-banner__close" onClick={() => setNotice(null)} aria-label="Dismiss notice">
            <X size={14} />
          </button>
        </div>
      )}

      {loading || !settings ? (
        <LoadingSkeleton variant="cards" count={2} label="Loading AI privacy & model settings..." />
      ) : (
        <form className="ds-ai-settings-sections" onSubmit={handleSave}>
          <Card
            title="Privacy, Network & Safety Controls"
            subtitle="Choose how DevStation handles local vs. external inference, .aiignore files, and secret redaction."
          >
            <div className="ds-ai-toggle-grid">
              <label className={`ds-ai-toggle-card ${settings.enabled ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={settings.enabled}
                  onChange={(e) => setSettings((p) => ({ ...p, enabled: e.target.checked }))}
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Enable AI Assistant</span>
                  <span className="ds-ai-toggle-card__desc">
                    Turn AI Assistant features on or off across DevStation.
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${settings.redact_secrets ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={settings.redact_secrets}
                  onChange={(e) => setSettings((p) => ({ ...p, redact_secrets: e.target.checked }))}
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Automatic Secret Redaction</span>
                  <span className="ds-ai-toggle-card__desc">
                    Scan and mask detected secrets and tokens before sending AI context.
                  </span>
                </span>
              </label>

              <label
                className={`ds-ai-toggle-card is-warn ${
                  settings.allow_external_providers && !settings.offline_mode ? 'is-active' : ''
                }`}
              >
                <input
                  type="checkbox"
                  checked={Boolean(settings.allow_external_providers && !settings.offline_mode)}
                  onChange={(e) => {
                    const next = e.target.checked;
                    setSettings((p) => ({
                      ...p,
                      allow_external_providers: next,
                      offline_mode: next ? false : p.offline_mode,
                    }));
                    if (next && settings.offline_mode) {
                      setNotice('Strict Offline Mode was turned off to permit external API providers.');
                    }
                  }}
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Allow External API Providers</span>
                  <span className="ds-ai-toggle-card__desc">
                    Uncheck to restrict inference strictly to local engines (Ollama, LM Studio, llama.cpp).
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${settings.offline_mode ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={Boolean(settings.offline_mode)}
                  onChange={(e) => {
                    const next = e.target.checked;
                    setSettings((p) => ({
                      ...p,
                      offline_mode: next,
                      allow_external_providers: next ? false : p.allow_external_providers,
                    }));
                    if (next && settings.allow_external_providers) {
                      setNotice('External API providers were disabled because Strict Offline Mode is enabled.');
                    }
                  }}
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Strict Offline Mode</span>
                  <span className="ds-ai-toggle-card__desc">
                    Block all external network AI providers; use local runtimes only.
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${settings.allow_project_context ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={settings.allow_project_context}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, allow_project_context: e.target.checked }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Allow Project Context</span>
                  <span className="ds-ai-toggle-card__desc">
                    Permit explicitly selected project files, Git diffs, and logs in prompts.
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${(settings.aiignore_enabled ?? true) ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={Boolean(settings.aiignore_enabled ?? true)}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, aiignore_enabled: e.target.checked }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Enforce `.aiignore` Rules</span>
                  <span className="ds-ai-toggle-card__desc">
                    Automatically block files matching project `.aiignore` patterns from context &amp; indexing.
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${(settings.fallback_enabled ?? true) ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={Boolean(settings.fallback_enabled ?? true)}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, fallback_enabled: e.target.checked }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Local-First Fallback</span>
                  <span className="ds-ai-toggle-card__desc">
                    Ollama → LM Studio → llama.cpp; never auto-upgrades to paid APIs.
                  </span>
                </span>
              </label>

              <label className={`ds-ai-toggle-card ${settings.stream_enabled ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={settings.stream_enabled}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, stream_enabled: e.target.checked }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Progressive Streaming (SSE)</span>
                  <span className="ds-ai-toggle-card__desc">
                    Stream assistant replies progressively over Server-Sent Events.
                  </span>
                </span>
              </label>
            </div>
          </Card>

          <Card
            title="Custom System Instructions & Generation Bounds"
            subtitle="Configure shared prompt instructions, temperature, context budget, and retention limits."
          >
            <div className="ds-ai-form-stack">
              <label className="ds-field">
                <span>Global System Instructions Prefix (optional)</span>
                <textarea
                  className="ds-input"
                  rows={2}
                  value={settings.system_prompt_prefix || ''}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, system_prompt_prefix: e.target.value }))
                  }
                  placeholder="e.g. Prefer concise TypeScript/Python responses matching DevStation's existing repository patterns."
                />
              </label>

              <div className="ds-form-grid">
                <label className="ds-field">
                  <span>Default Execution Mode</span>
                  <select
                    className="ds-input"
                    value={settings.default_execution_mode || 'assist'}
                    onChange={(e) =>
                      setSettings((p) => ({ ...p, default_execution_mode: e.target.value }))
                    }
                  >
                    <option value="ask">Ask (Answer only, zero tools)</option>
                    <option value="observe">Observe (Read-only inspection only)</option>
                    <option value="assist">Assist (Plan + require approval)</option>
                    <option value="agent">Agent (Run low-risk steps; gate Level 2/3)</option>
                  </select>
                </label>
                <label className="ds-field">
                  <span>Explanation Level</span>
                  <select
                    className="ds-input"
                    value={settings.explanation_level || 'intermediate'}
                    onChange={(e) =>
                      setSettings((p) => ({ ...p, explanation_level: e.target.value }))
                    }
                  >
                    <option value="beginner">Beginner (Step-by-step)</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced (Concise technical)</option>
                  </select>
                </label>
                <label className="ds-field">
                  <span>Temperature</span>
                  <input
                    type="number"
                    step="0.1"
                    min={0}
                    max={2}
                    className="ds-input mono"
                    value={settings.temperature}
                    onChange={(e) => setSettings((p) => ({ ...p, temperature: e.target.value }))}
                  />
                  {fieldErrors.temperature && <span className="ds-field__error">{fieldErrors.temperature}</span>}
                </label>
                <label className="ds-field">
                  <span>Max Output Tokens</span>
                  <input
                    type="number"
                    min={64}
                    max={32768}
                    className="ds-input mono"
                    value={settings.max_tokens}
                    onChange={(e) => setSettings((p) => ({ ...p, max_tokens: e.target.value }))}
                  />
                  {fieldErrors.max_tokens && <span className="ds-field__error">{fieldErrors.max_tokens}</span>}
                </label>
                <label className="ds-field">
                  <span>Timeout (seconds)</span>
                  <input
                    type="number"
                    min={5}
                    max={180}
                    className="ds-input mono"
                    value={settings.timeout_seconds}
                    onChange={(e) => setSettings((p) => ({ ...p, timeout_seconds: e.target.value }))}
                  />
                  {fieldErrors.timeout_seconds && <span className="ds-field__error">{fieldErrors.timeout_seconds}</span>}
                </label>
                <label className="ds-field">
                  <span>Max Context Characters</span>
                  <input
                    type="number"
                    min={1000}
                    max={200000}
                    className="ds-input mono"
                    value={settings.max_context_chars}
                    onChange={(e) => setSettings((p) => ({ ...p, max_context_chars: e.target.value }))}
                  />
                  {fieldErrors.max_context_chars && <span className="ds-field__error">{fieldErrors.max_context_chars}</span>}
                </label>
                <label className="ds-field">
                  <span>Monthly Token Limit Warning (0 = none)</span>
                  <input
                    type="number"
                    min={0}
                    className="ds-input mono"
                    value={settings.monthly_token_limit ?? 0}
                    onChange={(e) =>
                      setSettings((p) => ({ ...p, monthly_token_limit: e.target.value }))
                    }
                  />
                  {fieldErrors.monthly_token_limit && (
                    <span className="ds-field__error">{fieldErrors.monthly_token_limit}</span>
                  )}
                </label>
                <label className="ds-field">
                  <span>Retention (days)</span>
                  <input
                    type="number"
                    min={1}
                    max={3650}
                    className="ds-input mono"
                    value={settings.retention_days}
                    onChange={(e) => setSettings((p) => ({ ...p, retention_days: e.target.value }))}
                  />
                  {fieldErrors.retention_days && <span className="ds-field__error">{fieldErrors.retention_days}</span>}
                </label>
              </div>
            </div>
          </Card>

          {providers.length > 0 && (
            <Card
              title="Role-Based Model Routing Matrix"
              subtitle="Route specific assistant modes to preferred local or allowed providers."
            >
              <div className="ds-ai-table-scroll">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Role / Mode</th>
                      <th>Preferred Provider</th>
                      <th>Preferred Model ID</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ROUTING_ROLES.map((role) => {
                      const route = (settings.role_routes_json || {})[role.id] || {};
                      return (
                        <tr key={role.id} className="ds-ai-table-row">
                          <td>
                            <strong>{role.label}</strong>
                          </td>
                          <td>
                            <select
                              className="ds-input"
                              value={route.provider_id ? String(route.provider_id) : ''}
                              onChange={(e) =>
                                updateRoleRoute(
                                  role.id,
                                  'provider_id',
                                  e.target.value ? Number(e.target.value) : null
                                )
                              }
                            >
                              <option value="">Default Routing</option>
                              {providers.map((p) => (
                                <option key={p.id} value={String(p.id)}>
                                  {p.name} ({p.provider_type})
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              className="ds-input mono"
                              list={`models-${role.id}`}
                              value={route.model || ''}
                              onChange={(e) => updateRoleRoute(role.id, 'model', e.target.value)}
                              placeholder="Auto"
                            />
                            <datalist id={`models-${role.id}`}>
                              {models.map((m) => (
                                <option key={`${m.provider_id}-${m.model_id}`} value={m.model_id} />
                              ))}
                            </datalist>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          <Card
            title="Custom Secret Redaction Patterns & Test Sandbox"
            subtitle="Add organization regex rules and test redaction before context ever leaves DevStation."
          >
            <div className="ds-ai-form-stack">
              <div className="ds-ai-inline-form">
                <label className="ds-field">
                  <span>Rule Label</span>
                  <input
                    className="ds-input"
                    value={newRule.label}
                    onChange={(e) => setNewRule((p) => ({ ...p, label: e.target.value }))}
                    placeholder="e.g. Internal Corp Token"
                  />
                </label>
                <label className="ds-field">
                  <span>Regex Pattern</span>
                  <input
                    className="ds-input mono"
                    value={newRule.pattern}
                    onChange={(e) => setNewRule((p) => ({ ...p, pattern: e.target.value }))}
                    placeholder="CORP_[A-Z0-9]{12,}"
                  />
                </label>
                <Button type="button" variant="secondary" size="sm" onClick={addCustomRedactionPattern}>
                  <Plus size={13} />
                  <span>Add Rule</span>
                </Button>
              </div>

              {(settings.redaction_patterns_json || []).length > 0 && (
                <div className="ds-ai-domain-list">
                  {settings.redaction_patterns_json.map((rp, i) => (
                    <span key={`${rp.label}-${i}`} className="ds-ai-domain-chip">
                      <strong>{rp.label}:</strong>
                      <span className="mono">{rp.pattern}</span>
                      <button
                        type="button"
                        className="ds-ai-domain-chip__revoke"
                        onClick={() =>
                          setSettings((p) => ({
                            ...p,
                            redaction_patterns_json: (p.redaction_patterns_json || []).filter(
                              (_, idx) => idx !== i
                            ),
                          }))
                        }
                        aria-label={`Remove pattern ${rp.label}`}
                      >
                        <Trash2 size={11} />
                      </button>
                    </span>
                  ))}
                </div>
              )}

              <div className="ds-ai-inline-form is-url">
                <label className="ds-field">
                  <span>Sample Text to Test Redaction</span>
                  <input
                    className="ds-input mono"
                    value={sampleSecretText}
                    onChange={(e) => setSampleSecretText(e.target.value)}
                  />
                </label>
                <Button type="button" variant="secondary" size="sm" onClick={handleTestRedaction}>
                  <FlaskConical size={13} />
                  <span>Test Redaction</span>
                </Button>
              </div>

              {redactionResult && (
                <div className="ds-ai-result-surface">
                  <div className="ds-ai-result-surface__bar">
                    <span>Redactions applied: {redactionResult.redactions_count}</span>
                    {redactionResult.matched_labels?.length > 0 && (
                      <span className="mono">
                        Matched rules: {redactionResult.matched_labels.join(', ')}
                      </span>
                    )}
                  </div>
                  <pre className="ds-ai-approval-diff">{redactionResult.sanitized_text}</pre>
                </div>
              )}
            </div>
          </Card>

          <div className="ds-ai-save-bar">
            <span className="ds-ai-save-bar__note">
              {isDirty
                ? 'Unsaved configuration changes.'
                : 'Changes apply immediately to new conversations and autonomous task runs.'}
            </span>
            <div className="ds-ai-btn-row">
              {isDirty && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setSettings(savedSnapshot);
                    setError(null);
                    setNotice('Discarded unsaved AI Settings changes.');
                  }}
                >
                  <RotateCcw size={13} />
                  <span>Discard</span>
                </Button>
              )}
              <Button type="submit" variant="primary" size="sm" disabled={saving || hasFieldErrors}>
                <Save size={14} />
                <span>{saving ? 'Saving...' : 'Save AI Settings'}</span>
              </Button>
            </div>
          </div>
        </form>
      )}
    </div>
  );
}
