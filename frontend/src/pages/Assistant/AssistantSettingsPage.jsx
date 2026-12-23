import { AlertTriangle, CheckCircle2, Save, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  fetchAISettings,
  normalizeApiError,
  updateAISettings,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function AssistantSettingsPage() {
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    let active = true;
    fetchAISettings()
      .then((data) => {
        if (!active) return;
        setSettings(data);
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

  async function handleSave(e) {
    e.preventDefault();
    if (!settings) return;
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
        allow_external_providers: settings.allow_external_providers,
        allow_project_context: settings.allow_project_context,
        redact_secrets: settings.redact_secrets,
        max_context_chars: Number(settings.max_context_chars),
        retention_days: Number(settings.retention_days),
        monthly_token_limit: settings.monthly_token_limit
          ? Number(settings.monthly_token_limit)
          : 0,
        default_execution_mode: settings.default_execution_mode,
        explanation_level: settings.explanation_level,
        offline_mode: settings.offline_mode,
        fallback_enabled: settings.fallback_enabled,
      });
      setSettings(updated);
      setNotice('AI Assistant preferences saved.');
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Settings &amp; Privacy</h1>
          <p className="ds-page-subtitle">
            Control whether AI is active, restrict inference to local providers only, enforce
            secret redaction, and configure retention limits.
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
        <div className="ds-ai-banner is-success" role="status">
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

      {loading || !settings ? (
        <LoadingSkeleton variant="cards" count={2} label="Loading AI privacy & model settings..." />
      ) : (
        <form className="ds-ai-settings-sections" onSubmit={handleSave}>
          <Card
            title="Privacy, Network & Safety Controls"
            subtitle="Choose how DevStation handles local vs. external inference and secret redaction."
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

              <label
                className={`ds-ai-toggle-card ${settings.redact_secrets ? 'is-active' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={settings.redact_secrets}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, redact_secrets: e.target.checked }))
                  }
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
                  settings.allow_external_providers ? 'is-active' : ''
                }`}
              >
                <input
                  type="checkbox"
                  checked={settings.allow_external_providers}
                  onChange={(e) =>
                    setSettings((p) => ({
                      ...p,
                      allow_external_providers: e.target.checked,
                    }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Allow External API Providers</span>
                  <span className="ds-ai-toggle-card__desc">
                    Uncheck to strictly enforce local-only Ollama inference.
                  </span>
                </span>
              </label>

              <label
                className={`ds-ai-toggle-card ${settings.offline_mode ? 'is-active' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={Boolean(settings.offline_mode)}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, offline_mode: e.target.checked }))
                  }
                />
                <span className="ds-ai-toggle-card__copy">
                  <span className="ds-ai-toggle-card__title">Strict Offline Mode</span>
                  <span className="ds-ai-toggle-card__desc">
                    Block all external network AI providers; use local runtimes only.
                  </span>
                </span>
              </label>

              <label
                className={`ds-ai-toggle-card ${
                  settings.allow_project_context ? 'is-active' : ''
                }`}
              >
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

              <label
                className={`ds-ai-toggle-card ${
                  (settings.fallback_enabled ?? true) ? 'is-active' : ''
                }`}
              >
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

              <label
                className={`ds-ai-toggle-card ${settings.stream_enabled ? 'is-active' : ''}`}
              >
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
            title="Generation Defaults & Retention Limits"
            subtitle="Set default reasoning behavior, output bounds, timeouts, and storage retention."
          >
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
                  <option value="agent">
                    Agent (Run approved low-risk steps; gate Level 2/3)
                  </option>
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
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, temperature: e.target.value }))
                  }
                />
              </label>
              <label className="ds-field">
                <span>Max Output Tokens</span>
                <input
                  type="number"
                  min={64}
                  max={32768}
                  className="ds-input mono"
                  value={settings.max_tokens}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, max_tokens: e.target.value }))
                  }
                />
              </label>
              <label className="ds-field">
                <span>Timeout (seconds)</span>
                <input
                  type="number"
                  min={5}
                  max={180}
                  className="ds-input mono"
                  value={settings.timeout_seconds}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, timeout_seconds: e.target.value }))
                  }
                />
              </label>
              <label className="ds-field">
                <span>Max Context Characters</span>
                <input
                  type="number"
                  min={1000}
                  max={200000}
                  className="ds-input mono"
                  value={settings.max_context_chars}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, max_context_chars: e.target.value }))
                  }
                />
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
              </label>
              <label className="ds-field">
                <span>Retention (days)</span>
                <input
                  type="number"
                  min={1}
                  max={3650}
                  className="ds-input mono"
                  value={settings.retention_days}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, retention_days: e.target.value }))
                  }
                />
              </label>
            </div>
          </Card>

          <div className="ds-ai-save-bar">
            <span className="ds-ai-save-bar__note">
              Changes apply immediately to new conversations and autonomous task runs.
            </span>
            <Button type="submit" variant="primary" size="sm" disabled={saving}>
              <Save size={14} />
              <span>{saving ? 'Saving...' : 'Save AI Settings'}</span>
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
