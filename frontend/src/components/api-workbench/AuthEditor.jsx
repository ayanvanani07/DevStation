import { Eye, EyeOff, Lock, Shield, ShieldOff } from 'lucide-react';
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

  const currentType = auth.type || 'none';
  const update = (patch) => onChange({ ...auth, ...patch });

  return (
    <div className="ds-auth-editor">
      <div className="ds-auth-segmented" role="radiogroup" aria-label="Authentication Method">
        {AUTH_TYPES.map((item) => {
          const active = currentType === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="radio"
              aria-checked={active}
              className={`ds-auth-segmented__btn ${active ? 'is-active' : ''}`}
              onClick={() => update({ type: item.id })}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      {currentType === 'none' ? (
        <div className="ds-auth-empty">
          <div className="ds-auth-empty__icon">
            <ShieldOff size={18} />
          </div>
          <strong>No authentication configured</strong>
          <span>This request will be sent without authorization headers or credentials.</span>
          <div className="ds-auth-card__footer">
            <Shield size={12} />
            <span>DPAPI encrypted vault ready ·</span>
            <Badge variant="muted">OAuth 2.0: Planned</Badge>
          </div>
        </div>
      ) : (
        <div className="ds-auth-card">
          {currentType === 'bearer' && (
            <div className="ds-form__field">
              <div className="ds-auth-label-row">
                <label htmlFor="auth-bearer-token">Bearer Token</label>
                {auth.has_secret && !auth.token && (
                  <span className="ds-auth-vault-badge">
                    <Lock size={11} />
                    <span>Saved in Vault</span>
                  </span>
                )}
              </div>
              <div className="ds-auth-secret-wrap">
                <input
                  id="auth-bearer-token"
                  type={showSecret ? 'text' : 'password'}
                  className="ds-input ds-auth-secret-input mono"
                  value={auth.token ?? auth.token_template ?? ''}
                  onChange={(e) => update({ token: e.target.value, clear_secret: false })}
                  placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'Paste token or {{api_token}}'}
                />
                <button
                  type="button"
                  className="ds-auth-eye-btn"
                  onClick={() => setShowSecret((prev) => !prev)}
                  aria-label={showSecret ? 'Hide token' : 'Show token'}
                >
                  {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>
          )}

          {currentType === 'basic' && (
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
                <div className="ds-auth-label-row">
                  <label htmlFor="auth-basic-pass">Password</label>
                  {auth.has_secret && !auth.password && (
                    <span className="ds-auth-vault-badge">
                      <Lock size={11} />
                      <span>Saved in Vault</span>
                    </span>
                  )}
                </div>
                <div className="ds-auth-secret-wrap">
                  <input
                    id="auth-basic-pass"
                    type={showSecret ? 'text' : 'password'}
                    className="ds-input ds-auth-secret-input mono"
                    value={auth.password ?? auth.token_template ?? ''}
                    onChange={(e) => update({ password: e.target.value, clear_secret: false })}
                    placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'password or {{api_pass}}'}
                  />
                  <button
                    type="button"
                    className="ds-auth-eye-btn"
                    onClick={() => setShowSecret((prev) => !prev)}
                    aria-label={showSecret ? 'Hide password' : 'Show password'}
                  >
                    {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>
            </div>
          )}

          {currentType === 'api_key' && (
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
                <div className="ds-auth-label-row">
                  <label htmlFor="auth-apikey-val">Key Value</label>
                  {auth.has_secret && !auth.api_key_value && (
                    <span className="ds-auth-vault-badge">
                      <Lock size={11} />
                      <span>Saved in Vault</span>
                    </span>
                  )}
                </div>
                <div className="ds-auth-secret-wrap">
                  <input
                    id="auth-apikey-val"
                    type={showSecret ? 'text' : 'password'}
                    className="ds-input ds-auth-secret-input mono"
                    value={auth.api_key_value ?? auth.token_template ?? ''}
                    onChange={(e) => update({ api_key_value: e.target.value, clear_secret: false })}
                    placeholder={auth.has_secret ? auth.masked_secret || '••••••••' : 'key value or {{api_key}}'}
                  />
                  <button
                    type="button"
                    className="ds-auth-eye-btn"
                    onClick={() => setShowSecret((prev) => !prev)}
                    aria-label={showSecret ? 'Hide API key' : 'Show API key'}
                  >
                    {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>
            </div>
          )}

          <div className="ds-auth-card__footer">
            <Shield size={12} />
            <span>Stored secrets are encrypted via Windows DPAPI and masked in UI &amp; history.</span>
            <Badge variant="muted">OAuth 2.0: Planned</Badge>
          </div>
        </div>
      )}
    </div>
  );
}
