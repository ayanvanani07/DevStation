import {
  AlertTriangle,
  Download,
  Edit2,
  Plug,
  Plus,
  RefreshCw,
  Shield,
  Trash2,
  Unplug,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createHostingConnection,
  deleteHostingConnection,
  fetchHostingConnections,
  fetchSupportedProviders,
  importHostedProjects,
  syncHostingConnection,
  testHostingConnection,
  updateHostingConnection,
} from '../../services/hostingService';
import { HostingNav } from './HostingNav';
import './HostingProviders.css';

function ProviderConnectionForm({ initial, providers, onSave, onCancel, saving }) {
  const [provider, setProvider] = useState(initial?.provider || 'vercel');
  const [name, setName] = useState(initial?.name || '');
  const [apiToken, setApiToken] = useState('');
  const [teamId, setTeamId] = useState(initial?.account_metadata?.team_id || '');
  const [error, setError] = useState(null);

  const capInfo = providers.find((p) => p.provider === provider);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Connection name is required.');
      return;
    }
    if (!initial && apiToken.trim().length < 4) {
      setError('API token is required.');
      return;
    }
    setError(null);
    try {
      await onSave({
        provider,
        name: name.trim(),
        api_token: apiToken.trim() || undefined,
        team_id: teamId.trim() || undefined,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save provider connection.');
    }
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="host-provider-select">Hosting Provider</label>
          <select
            id="host-provider-select"
            className="ds-input"
            value={provider}
            disabled={Boolean(initial)}
            onChange={(e) => setProvider(e.target.value)}
          >
            {(providers.length
              ? providers
              : [
                  { provider: 'vercel', display_name: 'Vercel' },
                  { provider: 'netlify', display_name: 'Netlify' },
                  { provider: 'github_pages', display_name: 'GitHub Pages' },
                ]
            ).map((p) => (
              <option key={p.provider} value={p.provider}>
                {p.display_name}
              </option>
            ))}
          </select>
        </div>

        <div className="ds-form__field">
          <label htmlFor="host-conn-name">Connection Label</label>
          <input
            id="host-conn-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Personal Vercel Account"
            required
          />
        </div>
      </div>

      {capInfo && (
        <div className="ds-hosting-scope-note">
          <Shield size={14} />
          <div>
            <div>{capInfo.token_help}</div>
            <div className="ds-hosting-scope-note__sub">
              Required permissions: {capInfo.required_scopes}
            </div>
          </div>
        </div>
      )}

      <div className="ds-form__field">
        <label htmlFor="host-api-token">
          API Token {initial ? '(leave blank to keep stored DPAPI token)' : ''}
        </label>
        <input
          id="host-api-token"
          type="password"
          className="ds-input mono"
          value={apiToken}
          onChange={(e) => setApiToken(e.target.value)}
          placeholder={initial ? '•••••••• (DPAPI vault)' : 'Paste personal access token...'}
          required={!initial}
        />
      </div>

      {provider === 'vercel' && (
        <div className="ds-form__field">
          <label htmlFor="host-team-id">Vercel Team ID (optional)</label>
          <input
            id="host-team-id"
            type="text"
            className="ds-input mono"
            value={teamId}
            onChange={(e) => setTeamId(e.target.value)}
            placeholder="team_..."
          />
        </div>
      )}

      <div className="ds-form__actions">
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="sm" disabled={saving}>
          {saving ? 'Verifying...' : initial ? 'Save Connection' : 'Verify & Connect'}
        </Button>
      </div>
    </form>
  );
}

export function HostingProvidersPage() {
  const navigate = useNavigate();

  const [providers, setProviders] = useState([]);
  const [connections, setConnections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [syncModalData, setSyncModalData] = useState(null); // { connection, remote_projects }
  const [selectedImportIds, setSelectedImportIds] = useState({});
  const [importing, setImporting] = useState(false);

  const reloadAll = async () => {
    const [provs, conns] = await Promise.all([fetchSupportedProviders(), fetchHostingConnections()]);
    setProviders(provs);
    setConnections(conns);
  };

  useEffect(() => {
    let active = true;
    Promise.all([fetchSupportedProviders(), fetchHostingConnections()])
      .then(([provs, conns]) => {
        if (!active) return;
        setProviders(provs);
        setConnections(conns);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load hosting providers.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (payload) => {
    setSaving(true);
    try {
      if (editing) {
        await updateHostingConnection(editing.id, payload);
        setEditing(null);
      } else {
        await createHostingConnection({ ...payload, verify_on_create: true });
        setShowModal(false);
      }
      await reloadAll();
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (id) => {
    setBusyId(id);
    setError(null);
    try {
      await testHostingConnection(id);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication check failed.');
      await reloadAll().catch(() => {});
    } finally {
      setBusyId(null);
    }
  };

  const handleSync = async (id) => {
    setBusyId(id);
    setError(null);
    try {
      const res = await syncHostingConnection(id);
      setSyncModalData(res);
      const initialSel = {};
      (res.remote_projects || []).forEach((rp) => {
        if (!rp.already_imported) initialSel[rp.provider_project_id] = false;
      });
      setSelectedImportIds(initialSel);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Synchronization failed.');
      await reloadAll().catch(() => {});
    } finally {
      setBusyId(null);
    }
  };

  const handleToggleDisconnect = async (conn) => {
    setBusyId(conn.id);
    setError(null);
    try {
      const action = conn.connection_status === 'connected' ? 'disconnect' : 'reconnect';
      await updateHostingConnection(conn.id, { action });
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update connection status.');
      await reloadAll().catch(() => {});
    } finally {
      setBusyId(null);
    }
  };

  const handleImportSelected = async () => {
    if (!syncModalData) return;
    const ids = Object.entries(selectedImportIds)
      .filter(([, checked]) => checked)
      .map(([id]) => id);
    if (ids.length === 0) return;

    setImporting(true);
    try {
      await importHostedProjects({
        hosting_connection_id: syncModalData.connection.id,
        provider_project_ids: ids,
      });
      setSyncModalData(null);
      navigate('/hosting/projects');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Project import failed.');
    } finally {
      setImporting(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteHostingConnection(deleteTarget.id);
      setDeleteTarget(null);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove connection.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="ds-hosting-providers">
      <HostingNav
        rightSlot={
          <Button variant="primary" size="sm" onClick={() => setShowModal(true)}>
            <Plus size={14} />
            <span>Add Provider</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {providers.length > 0 && (
        <Card title="Supported Provider Capabilities" subtitle="Operations strictly reflect what each provider REST API genuinely supports.">
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Trigger Deploy</th>
                  <th>Branch Select</th>
                  <th>Cancel Deploy</th>
                  <th>View Logs</th>
                  <th>Env Vars</th>
                </tr>
              </thead>
              <tbody>
                {providers.map((p) => (
                  <tr key={p.provider}>
                    <td>{p.display_name}</td>
                    <td>{p.can_trigger_deployment ? 'Supported' : 'Unsupported'}</td>
                    <td>{p.can_deploy_branch ? 'Supported' : 'Unsupported'}</td>
                    <td>{p.can_cancel_deployment ? 'Supported' : 'Unsupported'}</td>
                    <td>{p.can_view_logs ? 'Supported' : 'Unsupported'}</td>
                    <td>{p.can_manage_env_vars ? 'Supported' : 'Unsupported'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card
        title="Connected Accounts"
        subtitle="Tokens are stored encrypted via Windows DPAPI and never displayed again after saving."
      >
        {loading ? (
          <div className="ds-empty-state">Loading hosting provider connections...</div>
        ) : connections.length === 0 ? (
          <div className="ds-empty-state">
            No hosting provider accounts connected. Click &quot;Add Provider&quot; to connect Vercel, Netlify, or GitHub Pages.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Connection</th>
                  <th>Provider</th>
                  <th>Account</th>
                  <th>Status</th>
                  <th>Last Synced</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {connections.map((conn) => (
                  <tr key={conn.id}>
                    <td>
                      <div className="ds-hosting-conn-title">{conn.name}</div>
                      {conn.last_error && (
                        <div className="ds-db-conn-err">{conn.last_error}</div>
                      )}
                    </td>
                    <td>
                      <Badge variant="muted">{conn.provider}</Badge>
                    </td>
                    <td className="mono">{conn.account_name || '—'}</td>
                    <td>
                      <Badge
                        variant={conn.connection_status === 'connected' ? 'success' : 'error'}
                      >
                        {conn.connection_status}
                      </Badge>
                    </td>
                    <td className="mono">
                      {conn.last_synced_at
                        ? new Date(conn.last_synced_at).toLocaleString()
                        : 'Never'}
                    </td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={busyId === conn.id}
                          onClick={() => handleTest(conn.id)}
                        >
                          <RefreshCw size={12} />
                          <span>Test</span>
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={busyId === conn.id}
                          onClick={() => handleSync(conn.id)}
                        >
                          <Download size={12} />
                          <span>Sync & Import</span>
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={busyId === conn.id}
                          onClick={() => handleToggleDisconnect(conn)}
                        >
                          {conn.connection_status === 'connected' ? (
                            <>
                              <Unplug size={12} />
                              <span>Disconnect</span>
                            </>
                          ) : (
                            <>
                              <Plug size={12} />
                              <span>Reconnect</span>
                            </>
                          )}
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setEditing(conn)}
                          aria-label={`Edit ${conn.name}`}
                        >
                          <Edit2 size={12} />
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setDeleteTarget(conn)}
                          aria-label={`Delete ${conn.name}`}
                        >
                          <Trash2 size={12} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={showModal || Boolean(editing)}
        title={editing ? `Edit Integration: ${editing.name}` : 'Connect Hosting Provider'}
        onClose={() => {
          setShowModal(false);
          setEditing(null);
        }}
        maxWidth={580}
      >
        <ProviderConnectionForm
          initial={editing}
          providers={providers}
          onSave={handleSave}
          onCancel={() => {
            setShowModal(false);
            setEditing(null);
          }}
          saving={saving}
        />
      </Modal>

      <Modal
        open={Boolean(syncModalData)}
        title={
          syncModalData
            ? `Import Projects from ${syncModalData.connection.name}`
            : 'Import Projects'
        }
        subtitle="Select remote sites/projects to register in DevStation. Does not trigger any deployment."
        onClose={() => setSyncModalData(null)}
        maxWidth={680}
      >
        {syncModalData && (
          <div className="ds-form">
            {syncModalData.remote_projects.length === 0 ? (
              <div className="ds-empty-state">
                No projects or Pages-enabled repositories returned by this account.
              </div>
            ) : (
              <div className="ds-hosting-import-list">
                {syncModalData.remote_projects.map((rp) => (
                  <label key={rp.provider_project_id} className="ds-hosting-import-row">
                    <input
                      type="checkbox"
                      checked={Boolean(selectedImportIds[rp.provider_project_id])}
                      onChange={(e) =>
                        setSelectedImportIds((prev) => ({
                          ...prev,
                          [rp.provider_project_id]: e.target.checked,
                        }))
                      }
                    />
                    <div className="ds-hosting-import-row__info">
                      <div className="ds-hosting-conn-title">
                        <span>{rp.name}</span>
                        {rp.framework && <Badge variant="muted">{rp.framework}</Badge>}
                        {rp.already_imported && <Badge variant="success">Imported</Badge>}
                      </div>
                      <div className="mono ds-hosting-import-row__url">
                        {rp.production_url || rp.repository_url || rp.provider_project_id}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            )}
            <div className="ds-form__actions">
              <Button variant="secondary" size="sm" onClick={() => setSyncModalData(null)}>
                Close
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={
                  importing || !Object.values(selectedImportIds).some(Boolean)
                }
                onClick={handleImportSelected}
              >
                {importing ? 'Importing...' : 'Import Selected Projects'}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Hosting Integration"
        message={
          deleteTarget
            ? `Delete hosting connection "${deleteTarget.name}" from DevStation?`
            : ''
        }
        detail="Encrypted API tokens and local hosted-project associations are removed; remote sites on Vercel, Netlify, or GitHub remain untouched."
        confirmLabel="Delete Integration"
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
