import { Eye, EyeOff } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../ui/Badge';
import './AuthEditor.css';

const AUTH_TYPES = [
  { id: 'none', label: 'No Auth' },
  { id: 'bearer', label: 'Bearer Token' },
  { id: 'basic', label: 'Basic Auth' },
  { id: 'api_key', label: 'API Key' },
];

export function AuthEditor({ auth, onChange }) {
  const [showSecret, setShowSecret] = useState(false);

  const update = (patch) => onChange({ ...auth, ...patch });

  return (
    <div className="ds-auth-editor">
      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="auth-type-select">Authentication Method</label>
          <select
            id="auth-type-select"
            className="ds-input"
            value={auth.type || 'none'}
            onChange={(e) => update({ type: e.target.value })}
          >
            {AUTH_TYPES.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="ds-auth-editor__note">
          <Badge variant="muted">OAuth 2.0: Planned</Badge>
          <span className="ds-muted-text">
            Stored secrets are encrypted via Windows DPAPI and masked in UI &amp; history.
          </span>
        </div>
      </div>

      {auth.type === 'bearer' && (
        <div className="ds-form__field">
          <label htmlFor="auth-bearer-token">
            Bearer Token {auth.has_secret && !auth.token ? '(Saved in Vault)' : ''}
          </label>
          <div className="ds-auth-secret-row">
            <input
              id="auth-bearer-token"
              type={showSecret ? 'text' : 'password'}
              className="ds-input mono"
              value={auth.token ?? auth.token_template ?? ''}
              onChange={(e) => update({ token: e.target.value, clear_secret: false })}
              placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'Paste token or {{api_token}}'}
            />
            <button
              type="button"
              className="ds-sidebar__collapse-btn"
              onClick={() => setShowSecret((prev) => !prev)}
              aria-label={showSecret ? 'Hide token' : 'Show token'}
            >
              {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
        </div>
      )}

      {auth.type === 'basic' && (
        <div className="ds-form__grid">
          <div className="ds-form__field">
            <label htmlFor="auth-basic-user">Username</label>
            <input
              id="auth-basic-user"
              type="text"
              className="ds-input mono"
              value={auth.username || ''}
              onChange={(e) => update({ username: e.target.value })}
              placeholder="username or {{api_user}}"
            />
          </div>
          <div className="ds-form__field">
            <label htmlFor="auth-basic-pass">
              Password {auth.has_secret && !auth.password ? '(Saved in Vault)' : ''}
            </label>
            <div className="ds-auth-secret-row">
              <input
                id="auth-basic-pass"
                type={showSecret ? 'text' : 'password'}
                className="ds-input mono"
                value={auth.password ?? auth.token_template ?? ''}
                onChange={(e) => update({ password: e.target.value, clear_secret: false })}
                placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'password or {{api_pass}}'}
              />
              <button
                type="button"
                className="ds-sidebar__collapse-btn"
                onClick={() => setShowSecret((prev) => !prev)}
                aria-label={showSecret ? 'Hide password' : 'Show password'}
              >
                {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
          </div>
        </div>
      )}

      {auth.type === 'api_key' && (
        <div className="ds-form__grid">
          <div className="ds-form__field">
            <label htmlFor="auth-apikey-name">Key Name</label>
            <input
              id="auth-apikey-name"
              type="text"
              className="ds-input mono"
              value={auth.api_key_name || ''}
              onChange={(e) => update({ api_key_name: e.target.value })}
              placeholder="X-API-Key"
            />
          </div>
          <div className="ds-form__field">
            <label htmlFor="auth-apikey-loc">Add To</label>
            <select
              id="auth-apikey-loc"
              className="ds-input"
              value={auth.api_key_location || 'header'}
              onChange={(e) => update({ api_key_location: e.target.value })}
            >
              <option value="header">Header</option>
              <option value="query">Query Parameter</option>
            </select>
          </div>
          <div className="ds-form__field">
            <label htmlFor="auth-apikey-val">
              Key Value {auth.has_secret && !auth.api_key_value ? '(Saved in Vault)' : ''}
            </label>
            <div className="ds-auth-secret-row">
              <input
                id="auth-apikey-val"
                type={showSecret ? 'text' : 'password'}
                className="ds-input mono"
                value={auth.api_key_value ?? auth.token_template ?? ''}
                onChange={(e) => update({ api_key_value: e.target.value, clear_secret: false })}
                placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'key value or {{api_key}}'}
              />
              <button
                type="button"
                className="ds-sidebar__collapse-btn"
                onClick={() => setShowSecret((prev) => !prev)}
                aria-label={showSecret ? 'Hide API key' : 'Show API key'}
              >
                {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
