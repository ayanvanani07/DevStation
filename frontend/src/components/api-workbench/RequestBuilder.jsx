import { Save, Send, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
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

export function RequestBuilder({
  request,
  onChange,
  onSend,
  onValidate,
  onSave,
  sending,
  saving,
  assertionsResult,
}) {
  const [activeTab, setActiveTab] = useState('params');

  const cfg = request.configuration;

  const updateConfig = (patch) => {
    onChange({
      ...request,
      configuration: { ...cfg, ...patch },
    });
  };

  return (
    <div className="ds-req-builder">
      <div className="ds-req-builder__name-row">
        <input
          type="text"
          className="ds-input ds-req-builder__name"
          value={request.name}
          onChange={(e) => onChange({ ...request, name: e.target.value })}
          placeholder="Request name"
          aria-label="Request name"
        />
        <div className="ds-table__actions">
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
        <select
          className="ds-input ds-req-builder__method mono"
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

        <input
          type="text"
          className="ds-input ds-req-builder__url mono"
          value={request.url}
          onChange={(e) => onChange({ ...request, url: e.target.value })}
          placeholder="http://127.0.0.1:8765/api/v1/health or {{base_url}}/users"
          aria-label="Request URL"
          required
        />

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
          return (
            <button
              key={tab.id}
              type="button"
              className={`ds-tab ${activeTab === tab.id ? 'is-active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
              {count > 0 ? ` (${count})` : ''}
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
