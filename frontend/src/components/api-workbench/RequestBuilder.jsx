import { motion } from 'motion/react';
import { Check, Copy, RotateCcw, Save, Send, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { TRANSITIONS, useMotionPreference } from '../../motion';
import { getAgentRootUrl } from '../../services/authSessionStore';
import { Button } from '../ui/Button';
import { AssertionResults } from './AssertionResults';
import { AuthEditor } from './AuthEditor';
import { BodyEditor } from './BodyEditor';
import { HeadersEditor } from './HeadersEditor';
import { QueryParamsEditor } from './QueryParamsEditor';
import './RequestBuilder.css';

const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'];

const TABS = [
  { id: 'params', label: 'Params' },
  { id: 'headers', label: 'Headers' },
  { id: 'body', label: 'Body' },
  { id: 'auth', label: 'Auth' },
  { id: 'tests', label: 'Tests' },
  { id: 'settings', label: 'Settings' },
];

function buildCurlCommand(request) {
  const parts = [`curl -X ${request.method || 'GET'}`];
  const cfg = request.configuration || {};
  (cfg.headers || []).forEach((h) => {
    if (h.enabled !== false && h.key) {
      parts.push(`-H "${h.key}: ${h.value || ''}"`);
    }
  });
  if (cfg.body?.type === 'json' && cfg.body?.text?.trim()) {
    parts.push(`-H "Content-Type: application/json"`);
    parts.push(`-d '${cfg.body.text.replace(/'/g, "'\\''")}'`);
  } else if (cfg.body?.type === 'raw' && cfg.body?.text) {
    parts.push(`-d '${cfg.body.text.replace(/'/g, "'\\''")}'`);
  }
  parts.push(`"${request.url || `${getAgentRootUrl()}/api/v1/health`}"`);
  return parts.join(' \\\n  ');
}

export function RequestBuilder({
  request,
  onChange,
  onSend,
  onValidate,
  onSave,
  onReset,
  sending,
  saving,
  assertionsResult,
}) {
  const [activeTab, setActiveTab] = useState('params');
  const [copiedCurl, setCopiedCurl] = useState(false);
  const { effectiveReduced } = useMotionPreference();

  const cfg = request.configuration;

  const updateConfig = (patch) => {
    onChange({
      ...request,
      configuration: { ...cfg, ...patch },
    });
  };

  const handleCopyCurl = async () => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(buildCurlCommand(request));
        setCopiedCurl(true);
        window.setTimeout(() => setCopiedCurl(false), 1600);
      }
    } catch {
      // Ignore clipboard failure in headless test environments
    }
  };

  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && request.url?.trim() && !sending) {
      e.preventDefault();
      onSend();
    }
  };

  const methodClass = `is-${(request.method || 'GET').toLowerCase()}`;
  const hasBody = cfg.body?.type && cfg.body.type !== 'none';
  const hasAuth = cfg.auth?.type && cfg.auth.type !== 'none';

  return (
    <div className="ds-req-builder" onKeyDown={handleKeyDown}>
      <div className="ds-req-builder__name-row">
        <div className="ds-req-builder__title-wrap">
          <input
            type="text"
            className="ds-input ds-req-builder__name"
            value={request.name}
            onChange={(e) => onChange({ ...request, name: e.target.value })}
            placeholder="Untitled Request"
            aria-label="Request name"
          />
          <span className="ds-req-builder__state-pill">
            {request.id ? 'Saved' : 'Draft'}
          </span>
        </div>
        <div className="ds-req-builder__toolbar">
          <Button variant="ghost" size="sm" onClick={handleCopyCurl} title="Copy as cURL command">
            {copiedCurl ? <Check size={13} /> : <Copy size={13} />}
            <span>{copiedCurl ? 'Copied cURL' : 'cURL'}</span>
          </Button>
          {onReset && (
            <Button variant="ghost" size="sm" onClick={onReset} title="Reset request fields">
              <RotateCcw size={13} />
              <span>Reset</span>
            </Button>
          )}
          <Button variant="secondary" size="sm" onClick={onValidate}>
            <ShieldCheck size={13} />
            <span>Validate</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={onSave} disabled={saving}>
            <Save size={13} />
            <span>{saving ? 'Saving...' : request.id ? 'Save' : 'Save As'}</span>
          </Button>
        </div>
      </div>

      <form
        className="ds-req-builder__url-bar"
        onSubmit={(e) => {
          e.preventDefault();
          onSend();
        }}
      >
        <div className="ds-req-pill">
          <select
            className={`ds-req-pill__method mono ${methodClass}`}
            value={request.method}
            onChange={(e) => onChange({ ...request, method: e.target.value })}
            aria-label="HTTP method"
          >
            {METHODS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>

          <span className="ds-req-pill__divider" aria-hidden="true" />

          <input
            type="text"
            className="ds-req-pill__url mono"
            value={request.url}
            onChange={(e) => onChange({ ...request, url: e.target.value })}
            placeholder="https://dummyjson.com/test or {{base_url}}/api/v1/health"
            aria-label="Request URL"
            required
          />
        </div>

        <Button type="submit" variant="primary" size="md" disabled={sending || !request.url.trim()}>
          <Send size={14} />
          <span>{sending ? 'Sending...' : 'Send'}</span>
        </Button>
      </form>

      <nav className="ds-tabs" aria-label="Request configuration sections">
        {TABS.map((tab) => {
          let count = 0;
          if (tab.id === 'params') count = (cfg.query_params || []).length;
          if (tab.id === 'headers') count = (cfg.headers || []).length;
          if (tab.id === 'tests') count = (cfg.assertions || []).length;
          const hasDot = (tab.id === 'body' && hasBody) || (tab.id === 'auth' && hasAuth);
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              className={`ds-tab ds-tab--motion ${isActive ? 'is-active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <span>
                {tab.label}
                {count > 0 ? ` (${count})` : ''}
              </span>
              {hasDot && <span className="ds-req-tab-dot" aria-hidden="true" />}
              {isActive && !effectiveReduced && (
                <motion.span
                  layoutId="req-builder-tabs"
                  className="ds-tab__indicator"
                  transition={TRANSITIONS.springSnappy}
                />
              )}
            </button>
          );
        })}
      </nav>

      <div className="ds-req-builder__panel">
        {activeTab === 'params' && (
          <QueryParamsEditor
            items={cfg.query_params || []}
            onChange={(next) => updateConfig({ query_params: next })}
          />
        )}

        {activeTab === 'headers' && (
          <HeadersEditor
            headers={cfg.headers || []}
            onChange={(next) => updateConfig({ headers: next })}
          />
        )}

        {activeTab === 'body' && (
          <BodyEditor
            body={cfg.body || { type: 'none', text: '', form_fields: [], multipart_fields: [] }}
            onChange={(next) => updateConfig({ body: next })}
          />
        )}

        {activeTab === 'auth' && (
          <AuthEditor
            auth={cfg.auth || { type: 'none' }}
            onChange={(next) => updateConfig({ auth: next })}
          />
        )}

        {activeTab === 'tests' && (
          <AssertionResults
            assertions={cfg.assertions || []}
            onChange={(next) => updateConfig({ assertions: next })}
            resultsSummary={assertionsResult}
          />
        )}

        {activeTab === 'settings' && (
          <div className="ds-req-settings">
            <div className="ds-form__field">
              <label htmlFor="req-timeout">Request Timeout (seconds, 1–60)</label>
              <input
                id="req-timeout"
                type="number"
                min={1}
                max={60}
                className="ds-input mono"
                value={cfg.timeout_seconds ?? 15}
                onChange={(e) =>
                  updateConfig({ timeout_seconds: Number(e.target.value) || 15 })
                }
              />
            </div>

            <label className="ds-checkbox">
              <input
                type="checkbox"
                checked={cfg.follow_redirects !== false}
                onChange={(e) => updateConfig({ follow_redirects: e.target.checked })}
              />
              <span>Follow HTTP redirects (max 5 hops, DNS re-validated per hop)</span>
            </label>

            <label className="ds-checkbox">
              <input
                type="checkbox"
                checked={cfg.verify_tls !== false}
                onChange={(e) =>
                  updateConfig({
                    verify_tls: e.target.checked,
                    confirm_insecure_tls: e.target.checked ? false : cfg.confirm_insecure_tls,
                  })
                }
              />
              <span>Verify TLS certificates (recommended)</span>
            </label>

            {cfg.verify_tls === false && (
              <label className="ds-checkbox ds-req-settings__warn">
                <input
                  type="checkbox"
                  checked={Boolean(cfg.confirm_insecure_tls)}
                  onChange={(e) => updateConfig({ confirm_insecure_tls: e.target.checked })}
                />
                <span>
                  Confirm insecure TLS: allow self-signed or unverified certificates for this request
                </span>
              </label>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
