import { AlertTriangle, CheckCircle2, Edit2, Plus, Shield, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  activateApiEnvironment,
  createApiEnvironment,
  deleteApiEnvironment,
  fetchApiCollections,
  fetchApiEnvironments,
  updateApiEnvironment,
} from '../../services/apiWorkbenchService';
import { ApiWorkbenchNav } from './ApiWorkbenchNav';
import './Environments.css';

function EnvironmentForm({ initial, collections, onSave, onCancel, saving }) {
  const [name, setName] = useState(initial?.name || '');
  const [description, setDescription] = useState(initial?.description || '');
  const [scope, setScope] = useState(initial?.scope || 'environment');
  const [collectionId, setCollectionId] = useState(
    initial?.collection_id ? String(initial.collection_id) : ''
  );
  const [isActive, setIsActive] = useState(Boolean(initial?.is_active));
  const [variables, setVariables] = useState(() =>
    (initial?.variables || []).map((v) => ({
      key: v.key,
      value: v.is_sensitive ? '' : v.value || '',
      masked_value: v.masked_value || null,
      is_sensitive: Boolean(v.is_sensitive),
      has_secret: Boolean(v.has_secret),
      preserve_existing_secret: Boolean(v.is_sensitive && v.has_secret),
    }))
  );
  const [error, setError] = useState(null);

  const addVar = () => {
    setVariables((prev) => [
      ...prev,
      {
        key: '',
        value: '',
        masked_value: null,
        is_sensitive: false,
        has_secret: false,
        preserve_existing_secret: false,
      },
    ]);
  };

  const updateVar = (idx, patch) => {
    setVariables((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
  };

  const removeVar = (idx) => {
    setVariables((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Environment name is required.');
      return;
    }
    const cleanVars = variables
      .filter((v) => v.key.trim())
      .map((v) => ({
        key: v.key.trim(),
        value: v.value,
        is_sensitive: Boolean(v.is_sensitive),
        preserve_existing_secret: Boolean(
          v.is_sensitive && v.has_secret && !v.value
        ),
      }));

    setError(null);
    await onSave({
      name: name.trim(),
      description: description.trim() || null,
      scope,
      collection_id: scope === 'collection' && collectionId ? Number(collectionId) : null,
      is_active: isActive,
      variables: cleanVars,
    });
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
          <label htmlFor="env-name">Environment Name</label>
          <input
            id="env-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Local Development"
            required
          />
        </div>

        <div className="ds-form__field">
          <label htmlFor="env-scope">Variable Scope</label>
          <select
            id="env-scope"
            className="ds-input"
            value={scope}
            onChange={(e) => setScope(e.target.value)}
          >
            <option value="global">Global (lowest precedence)</option>
            <option value="environment">Environment</option>
            <option value="collection">Collection (highest precedence)</option>
          </select>
        </div>
      </div>

      {scope === 'collection' && (
        <div className="ds-form__field">
          <label htmlFor="env-collection">Bound Collection</label>
          <select
            id="env-collection"
            className="ds-input"
            value={collectionId}
            onChange={(e) => setCollectionId(e.target.value)}
          >
            <option value="">Select collection...</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="ds-form__field">
        <label htmlFor="env-desc">Description</label>
        <input
          id="env-desc"
          type="text"
          className="ds-input"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Optional environment notes..."
        />
      </div>

      {!initial && (
        <label className="ds-checkbox">
          <input
            type="checkbox"
            checked={isActive}
            onChange={(e) => setIsActive(e.target.checked)}
          />
          <span>Activate immediately after creation</span>
        </label>
      )}

      <div className="ds-env-vars-editor">
        <div className="ds-env-vars-editor__head">
          <span className="ds-section-heading">Variables (use as {'{{key}}'})</span>
          <Button variant="secondary" size="sm" onClick={addVar}>
            <Plus size={12} />
            <span>Add Variable</span>
          </Button>
        </div>

        {variables.length === 0 ? (
          <div className="ds-kv-editor__empty">No variables defined yet.</div>
        ) : (
          variables.map((item, idx) => (
            <div key={`var-${idx}`} className="ds-env-vars-editor__row">
              <input
                type="text"
                className="ds-input mono"
                value={item.key}
                onChange={(e) => updateVar(idx, { key: e.target.value })}
                placeholder="base_url"
                aria-label={`Variable key ${idx + 1}`}
              />
              <input
                type={item.is_sensitive ? 'password' : 'text'}
                className="ds-input mono"
                value={item.value}
                onChange={(e) =>
                  updateVar(idx, {
                    value: e.target.value,
                    preserve_existing_secret: false,
                  })
                }
                placeholder={
                  item.is_sensitive && item.has_secret
                    ? `${item.masked_value || '••••'} (leave blank to keep stored DPAPI secret)`
                    : 'Value'
                }
                aria-label={`Variable value ${idx + 1}`}
              />
              <label className="ds-checkbox">
                <input
                  type="checkbox"
                  checked={item.is_sensitive}
                  onChange={(e) => updateVar(idx, { is_sensitive: e.target.checked })}
                />
                <span>Secret</span>
              </label>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => removeVar(idx)}
                aria-label={`Remove variable ${idx + 1}`}
              >
                <Trash2 size={13} />
              </Button>
            </div>
          ))
        )}
      </div>

      <div className="ds-form__actions">
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="sm" disabled={saving}>
          {saving ? 'Saving...' : initial ? 'Save Environment' : 'Create Environment'}
        </Button>
      </div>
    </form>
  );
}

export function EnvironmentsPage() {
  const [environments, setEnvironments] = useState([]);
  const [collections, setCollections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadData = useCallback(async () => {
    const [envs, cols] = await Promise.all([fetchApiEnvironments(), fetchApiCollections()]);
    setEnvironments(envs);
    setCollections(cols);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchApiEnvironments(), fetchApiCollections()])
      .then(([envs, cols]) => {
        if (!active) return;
        setEnvironments(envs);
        setCollections(cols);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load environments.');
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
        await updateApiEnvironment(editing.id, payload);
        setEditing(null);
      } else {
        await createApiEnvironment(payload);
        setShowCreate(false);
      }
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save environment.');
    } finally {
      setSaving(false);
    }
  };

  const handleActivate = async (envId) => {
    try {
      await activateApiEnvironment(envId);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to activate environment.');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteApiEnvironment(deleteTarget.id);
      setDeleteTarget(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete environment.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="ds-api-envs">
      <ApiWorkbenchNav
        rightSlot={
          <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
            <Plus size={14} />
            <span>New Environment</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Variable Precedence & Vault Policy"
        subtitle="Variables resolve in order: global < active environment < collection-bound environment."
      >
        <div className="ds-api-envs__policy">
          <Shield size={15} />
          <span>
            Sensitive variables are encrypted at rest via Windows DPAPI and never returned in plaintext
            or recorded in execution history.
          </span>
        </div>
      </Card>

      {loading ? (
        <div className="ds-empty-state">Loading environments...</div>
      ) : environments.length === 0 ? (
        <Card title="No Environments" subtitle="Create an environment to reuse {{base_url}} or API tokens.">
          <div className="ds-empty-state">No API environments configured yet.</div>
        </Card>
      ) : (
        <div className="ds-api-envs__grid">
          {environments.map((env) => (
            <Card
              key={env.id}
              title={env.name}
              subtitle={env.description || `Scope: ${env.scope}`}
              actions={
                <div className="ds-table__actions">
                  <Badge variant={env.is_active ? 'success' : 'muted'}>
                    {env.is_active ? 'Active' : env.scope}
                  </Badge>
                  {!env.is_active && env.scope === 'environment' && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleActivate(env.id)}
                    >
                      <CheckCircle2 size={13} />
                      <span>Activate</span>
                    </Button>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setEditing(env)}
                    aria-label={`Edit ${env.name}`}
                  >
                    <Edit2 size={13} />
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setDeleteTarget(env)}
                    aria-label={`Delete ${env.name}`}
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
              }
            >
              {(env.variables || []).length === 0 ? (
                <div className="ds-empty-state">No variables defined.</div>
              ) : (
                <div className="ds-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Key</th>
                        <th>Value</th>
                        <th>Protection</th>
                      </tr>
                    </thead>
                    <tbody>
                      {env.variables.map((v) => (
                        <tr key={v.id}>
                          <td className="mono">{v.key}</td>
                          <td className="mono">
                            {v.is_sensitive ? v.masked_value || '••••••••' : v.value || '—'}
                          </td>
                          <td>
                            <Badge variant={v.is_sensitive ? 'warning' : 'muted'}>
                              {v.is_sensitive ? 'Encrypted Secret' : 'Plain Variable'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={showCreate || Boolean(editing)}
        title={editing ? `Edit Environment: ${editing.name}` : 'Create API Environment'}
        onClose={() => {
          setShowCreate(false);
          setEditing(null);
        }}
        maxWidth={680}
      >
        <EnvironmentForm
          initial={editing}
          collections={collections}
          onSave={handleSave}
          onCancel={() => {
            setShowCreate(false);
            setEditing(null);
          }}
          saving={saving}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Environment"
        message={deleteTarget ? `Delete environment "${deleteTarget.name}"?` : ''}
        detail="All variables and encrypted secrets belonging to this environment will be deleted."
        confirmLabel="Delete Environment"
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
