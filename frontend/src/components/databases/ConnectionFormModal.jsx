import { CheckCircle2, FileSearch, ShieldAlert, XCircle } from 'lucide-react';
import { useState } from 'react';
import { testDatabaseConnection } from '../../services/databaseService';
import { Button } from '../ui/Button';
import './ConnectionFormModal.css';

const DEFAULT_PORTS = {
  sqlite: '',
  postgresql: '5432',
  mysql: '3306',
};

const SSL_MODES = ['prefer', 'require', 'verify-ca', 'verify-full', 'allow', 'disable'];

export function ConnectionFormModal({ initial = null, onSubmit, onCancel, saving = false }) {
  const [name, setName] = useState(initial?.name || '');
  const [databaseType, setDatabaseType] = useState(initial?.database_type || 'sqlite');
  const [sqliteFilePath, setSqliteFilePath] = useState(initial?.sqlite_file_path || '');
  const [host, setHost] = useState(initial?.host || '127.0.0.1');
  const [port, setPort] = useState(
    initial?.port ? String(initial.port) : DEFAULT_PORTS[initial?.database_type || 'sqlite']
  );
  const [databaseName, setDatabaseName] = useState(initial?.database_name || '');
  const [username, setUsername] = useState(initial?.username || '');
  const [password, setPassword] = useState('');
  const [clearPassword, setClearPassword] = useState(false);
  const [sslMode, setSslMode] = useState(initial?.ssl_configuration?.mode || 'prefer');
  const [sslRootCert, setSslRootCert] = useState(initial?.ssl_configuration?.sslrootcert || '');
  const [isReadOnly, setIsReadOnly] = useState(Boolean(initial?.is_read_only));

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [formError, setFormError] = useState(null);

  const handleTypeChange = (nextType) => {
    setDatabaseType(nextType);
    setTestResult(null);
    if (!initial) {
      setPort(DEFAULT_PORTS[nextType] || '');
    }
  };

  const handleBrowseSqlite = async () => {
    if (!window.devstationDesktop?.selectFiles) return;
    const res = await window.devstationDesktop.selectFiles();
    if (!res.canceled && Array.isArray(res.paths) && res.paths[0]) {
      setSqliteFilePath(res.paths[0]);
      setTestResult(null);
    }
  };

  const buildPayload = () => {
    const base = {
      name: name.trim(),
      database_type: databaseType,
      is_read_only: isReadOnly,
    };

    if (databaseType === 'sqlite') {
      return {
        ...base,
        sqlite_file_path: sqliteFilePath.trim(),
      };
    }

    return {
      ...base,
      host: host.trim(),
      port: port ? Number(port) : Number(DEFAULT_PORTS[databaseType]),
      database_name: databaseName.trim(),
      username: username.trim() || null,
      password: password || null,
      ...(initial ? { clear_password: clearPassword } : {}),
      ssl_configuration: {
        mode: sslMode,
        sslrootcert: sslRootCert.trim() || null,
      },
    };
  };

  const handleTest = async () => {
    setTesting(true);
    setFormError(null);
    setTestResult(null);
    try {
      const payload = buildPayload();
      const res = await testDatabaseConnection({
        ...payload,
        connection_id: initial?.id || null,
      });
      setTestResult(res);
    } catch (err) {
      setTestResult({
        success: false,
        message: err instanceof Error ? err.message : 'Connection test failed.',
      });
    } finally {
      setTesting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError('Connection name is required.');
      return;
    }
    if (databaseType === 'sqlite' && !sqliteFilePath.trim()) {
      setFormError('SQLite database file path is required.');
      return;
    }
    if (databaseType !== 'sqlite' && (!host.trim() || !databaseName.trim())) {
      setFormError('Host and database name are required.');
      return;
    }

    setFormError(null);
    try {
      await onSubmit(buildPayload());
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save connection.');
    }
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {formError && (
        <div className="ds-form__error" role="alert">
          {formError}
        </div>
      )}

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="db-conn-name">Connection Name</label>
          <input
            id="db-conn-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Local Analytics SQLite"
            required
          />
        </div>

        <div className="ds-form__field">
          <label htmlFor="db-conn-type">Database Engine</label>
          <select
            id="db-conn-type"
            className="ds-input"
            value={databaseType}
            onChange={(e) => handleTypeChange(e.target.value)}
          >
            <option value="sqlite">SQLite</option>
            <option value="postgresql">PostgreSQL</option>
            <option value="mysql">MySQL</option>
          </select>
        </div>
      </div>

      {databaseType === 'sqlite' ? (
        <div className="ds-form__field">
          <label htmlFor="db-sqlite-path">SQLite File Path</label>
          <div className="ds-form__path-row">
            <input
              id="db-sqlite-path"
              type="text"
              className="ds-input mono"
              value={sqliteFilePath}
              onChange={(e) => setSqliteFilePath(e.target.value)}
              placeholder="D:\Projects\app\data.db"
              required
            />
            {typeof window !== 'undefined' && window.devstationDesktop?.selectFiles && (
              <Button variant="secondary" size="md" onClick={handleBrowseSqlite}>
                <FileSearch size={14} />
                <span>Browse</span>
              </Button>
            )}
          </div>
          <span className="ds-db-form-hint">
            Must point to an existing `.db`, `.sqlite`, `.sqlite3`, `.db3`, or `.s3db` file outside
            protected system directories.
          </span>
        </div>
      ) : (
        <>
          <div className="ds-form__grid">
            <div className="ds-form__field">
              <label htmlFor="db-conn-host">Host</label>
              <input
                id="db-conn-host"
                type="text"
                className="ds-input mono"
                value={host}
                onChange={(e) => setHost(e.target.value)}
                placeholder="127.0.0.1"
                required
              />
            </div>

            <div className="ds-form__field">
              <label htmlFor="db-conn-port">Port</label>
              <input
                id="db-conn-port"
                type="number"
                className="ds-input mono"
                value={port}
                onChange={(e) => setPort(e.target.value)}
                min={1}
                max={65535}
                required
              />
            </div>
          </div>

          <div className="ds-form__grid">
            <div className="ds-form__field">
              <label htmlFor="db-conn-dbname">Database Name</label>
              <input
                id="db-conn-dbname"
                type="text"
                className="ds-input mono"
                value={databaseName}
                onChange={(e) => setDatabaseName(e.target.value)}
                placeholder="app_dev"
                required
              />
            </div>

            <div className="ds-form__field">
              <label htmlFor="db-conn-user">Username</label>
              <input
                id="db-conn-user"
                type="text"
                className="ds-input mono"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={databaseType === 'postgresql' ? 'postgres' : 'root'}
              />
            </div>
          </div>

          <div className="ds-form__grid">
            <div className="ds-form__field">
              <label htmlFor="db-conn-pass">
                Password {initial?.has_password ? '(stored encrypted in DPAPI vault)' : ''}
              </label>
              <input
                id="db-conn-pass"
                type="password"
                className="ds-input mono"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  setClearPassword(false);
                }}
                placeholder={
                  initial?.has_password
                    ? 'Leave blank to keep existing stored password'
                    : 'Optional password'
                }
              />
            </div>

            <div className="ds-form__field">
              <label htmlFor="db-conn-ssl">SSL / TLS Mode</label>
              <select
                id="db-conn-ssl"
                className="ds-input mono"
                value={sslMode}
                onChange={(e) => setSslMode(e.target.value)}
              >
                {SSL_MODES.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {(sslMode === 'verify-ca' || sslMode === 'verify-full') && (
            <div className="ds-form__field">
              <label htmlFor="db-conn-cert">CA Certificate Path (optional)</label>
              <input
                id="db-conn-cert"
                type="text"
                className="ds-input mono"
                value={sslRootCert}
                onChange={(e) => setSslRootCert(e.target.value)}
                placeholder="C:\certs\ca.pem"
              />
            </div>
          )}

          {initial?.has_password && (
            <label className="ds-checkbox">
              <input
                type="checkbox"
                checked={clearPassword}
                onChange={(e) => {
                  setClearPassword(e.target.checked);
                  if (e.target.checked) setPassword('');
                }}
              />
              <span>Clear stored password from credential vault</span>
            </label>
          )}
        </>
      )}

      <label className="ds-checkbox">
        <input
          type="checkbox"
          checked={isReadOnly}
          onChange={(e) => setIsReadOnly(e.target.checked)}
        />
        <span>
          <ShieldAlert size={13} style={{ verticalAlign: 'text-bottom', marginRight: 4 }} />
          Enforce Read-Only Mode (blocks writes at session level and in query executor)
        </span>
      </label>

      {testResult && (
        <div
          className={`ds-db-test-banner ${testResult.success ? 'is-ok' : 'is-err'}`}
          role="status"
        >
          <div className="ds-db-test-banner__head">
            {testResult.success ? <CheckCircle2 size={14} /> : <XCircle size={14} />}
            <span>{testResult.message}</span>
          </div>
          {testResult.server_version && (
            <div className="mono ds-db-test-banner__meta">
              {testResult.server_version}
              {testResult.latency_ms !== undefined && testResult.latency_ms !== null
                ? ` • ${testResult.latency_ms} ms`
                : ''}
            </div>
          )}
          {testResult.driver_install_hint && (
            <div className="mono ds-db-test-banner__hint">{testResult.driver_install_hint}</div>
          )}
        </div>
      )}

      <div className="ds-form__actions ds-db-form-actions">
        <Button variant="secondary" size="md" onClick={handleTest} disabled={testing || saving}>
          {testing ? 'Testing...' : 'Test Connection'}
        </Button>
        <div className="ds-table__actions">
          <Button variant="secondary" size="md" onClick={onCancel} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="md" disabled={saving}>
            {saving ? 'Saving...' : initial ? 'Save Connection' : 'Add Connection'}
          </Button>
        </div>
      </div>
    </form>
  );
}
