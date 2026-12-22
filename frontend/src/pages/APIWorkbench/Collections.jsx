import {
  AlertTriangle,
  Copy,
  Edit2,
  Folder,
  FolderPlus,
  Plus,
  Search,
  Send,
  Trash2,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createApiCollection,
  createApiFolder,
  deleteApiCollection,
  deleteSavedApiRequest,
  duplicateSavedApiRequest,
  fetchApiCollections,
  updateApiCollection,
} from '../../services/apiWorkbenchService';
import { ApiWorkbenchNav } from './ApiWorkbenchNav';
import './Collections.css';

function CollectionFormModal({ initial, onSave, onCancel, saving }) {
  const [name, setName] = useState(initial?.name || '');
  const [description, setDescription] = useState(initial?.description || '');
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Collection name is required.');
      return;
    }
    setError(null);
    await onSave({
      name: name.trim(),
      description: description.trim() || null,
    });
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}
      <div className="ds-form__field">
        <label htmlFor="col-form-name">Collection Name</label>
        <input
          id="col-form-name"
          type="text"
          className="ds-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="DevStation Local API"
          required
        />
      </div>
      <div className="ds-form__field">
        <label htmlFor="col-form-desc">Description</label>
        <textarea
          id="col-form-desc"
          className="ds-input"
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Optional description for this API collection..."
        />
      </div>
      <div className="ds-form__actions">
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="sm" disabled={saving}>
          {saving ? 'Saving...' : initial ? 'Save Changes' : 'Create Collection'}
        </Button>
      </div>
    </form>
  );
}

export function CollectionsPage() {
  const { collectionId } = useParams();
  const navigate = useNavigate();

  const [collections, setCollections] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingCollection, setEditingCollection] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReqTarget, setDeleteReqTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');

  const loadCollections = useCallback(async (searchQuery = '') => {
    const items = await fetchApiCollections(searchQuery);
    setCollections(items);
  }, []);

  useEffect(() => {
    let active = true;
    fetchApiCollections(search)
      .then((items) => {
        if (!active) return;
        setCollections(items);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to load API collections.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search]);

  const selectedCollection = collectionId
    ? collections.find((c) => String(c.id) === String(collectionId)) || null
    : collections[0] || null;

  const handleSaveCollection = async (payload) => {
    setSaving(true);
    try {
      if (editingCollection) {
        await updateApiCollection(editingCollection.id, payload);
        setEditingCollection(null);
      } else {
        const created = await createApiCollection(payload);
        setShowCreateModal(false);
        navigate(`/api-workbench/collections/${created.id}`);
      }
      await loadCollections(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save collection.');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDeleteCollection = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteApiCollection(deleteTarget.id);
      if (String(deleteTarget.id) === String(collectionId)) {
        navigate('/api-workbench/collections');
      }
      setDeleteTarget(null);
      await loadCollections(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete collection.');
    } finally {
      setDeleting(false);
    }
  };

  const handleAddFolder = async (e) => {
    e.preventDefault();
    if (!selectedCollection || !newFolderName.trim()) return;
    try {
      await createApiFolder(selectedCollection.id, { name: newFolderName.trim() });
      setNewFolderName('');
      await loadCollections(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create folder.');
    }
  };

  const handleDuplicate = async (reqId) => {
    try {
      await duplicateSavedApiRequest(reqId);
      await loadCollections(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to duplicate request.');
    }
  };

  const handleDeleteReq = async () => {
    if (!deleteReqTarget) return;
    setDeleting(true);
    try {
      await deleteSavedApiRequest(deleteReqTarget.id);
      setDeleteReqTarget(null);
      await loadCollections(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete request.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="ds-api-collections">
      <ApiWorkbenchNav
        rightSlot={
          <Button variant="primary" size="sm" onClick={() => setShowCreateModal(true)}>
            <Plus size={14} />
            <span>New Collection</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-api-collections__layout">
        <Card
          title="Collections"
          subtitle={`${collections.length} saved collection${collections.length === 1 ? '' : 's'}`}
          actions={
            <div className="ds-projects__search-wrap">
              <Search size={13} className="ds-projects__search-icon" />
              <input
                type="search"
                className="ds-input ds-projects__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search collections..."
                aria-label="Search collections"
              />
            </div>
          }
        >
          {loading ? (
            <div className="ds-empty-state">Loading collections...</div>
          ) : collections.length === 0 ? (
            <div className="ds-empty-state">
              No collections yet. Create one or import a Postman/OpenAPI specification.
            </div>
          ) : (
            <div className="ds-api-collections__list">
              {collections.map((col) => {
                const isSelected = selectedCollection?.id === col.id;
                return (
                  <div
                    key={col.id}
                    className={`ds-api-col-card ${isSelected ? 'is-selected' : ''}`}
                  >
                    <Link
                      to={`/api-workbench/collections/${col.id}`}
                      className="ds-api-col-card__main"
                    >
                      <div className="ds-api-col-card__title">{col.name}</div>
                      {col.description && (
                        <div className="ds-api-col-card__desc">{col.description}</div>
                      )}
                      <div className="ds-api-col-card__meta">
                        <span>{col.folder_count} folders</span>
                        <span>•</span>
                        <span>{col.request_count} requests</span>
                      </div>
                    </Link>
                    <div className="ds-table__actions">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setEditingCollection(col)}
                        title="Edit collection"
                        aria-label={`Edit ${col.name}`}
                      >
                        <Edit2 size={13} />
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setDeleteTarget(col)}
                        title="Delete collection"
                        aria-label={`Delete ${col.name}`}
                      >
                        <Trash2 size={13} />
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <Card
          title={selectedCollection ? selectedCollection.name : 'Collection Inspector'}
          subtitle={
            selectedCollection
              ? selectedCollection.description || 'Manage folders and saved HTTP requests.'
              : 'Select a collection to inspect its folders and requests.'
          }
          actions={
            selectedCollection && (
              <Link to="/api-workbench">
                <Button variant="secondary" size="sm">
                  <Send size={13} />
                  <span>Open Workbench</span>
                </Button>
              </Link>
            )
          }
        >
          {!selectedCollection ? (
            <div className="ds-empty-state">Select a collection from the list.</div>
          ) : (
            <div className="ds-api-col-detail">
              <form className="ds-api-col-detail__folder-form" onSubmit={handleAddFolder}>
                <input
                  type="text"
                  className="ds-input"
                  value={newFolderName}
                  onChange={(e) => setNewFolderName(e.target.value)}
                  placeholder="New folder name (e.g., Auth, Projects)..."
                  aria-label="New folder name"
                />
                <Button type="submit" variant="secondary" size="sm" disabled={!newFolderName.trim()}>
                  <FolderPlus size={13} />
                  <span>Add Folder</span>
                </Button>
              </form>

              {(selectedCollection.folders || []).length > 0 && (
                <div className="ds-api-col-detail__folders">
                  {selectedCollection.folders.map((folder) => (
                    <Badge key={folder.id} variant="muted">
                      <Folder size={12} />
                      <span>{folder.name}</span>
                    </Badge>
                  ))}
                </div>
              )}

              {(selectedCollection.requests || []).length === 0 ? (
                <div className="ds-empty-state">
                  No requests in this collection yet. Save a request from the Workbench.
                </div>
              ) : (
                <div className="ds-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Method</th>
                        <th>Name</th>
                        <th>URL</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedCollection.requests.map((req) => (
                        <tr key={req.id}>
                          <td>
                            <Badge variant="muted">
                              <span className="mono">{req.method}</span>
                            </Badge>
                          </td>
                          <td>{req.name}</td>
                          <td className="mono ds-api-col-detail__url">{req.url}</td>
                          <td>
                            <div className="ds-table__actions">
                              <Link to={`/api-workbench/requests/${req.id}`}>
                                <Button variant="secondary" size="sm">
                                  Open
                                </Button>
                              </Link>
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => handleDuplicate(req.id)}
                                title="Duplicate"
                                aria-label={`Duplicate ${req.name}`}
                              >
                                <Copy size={13} />
                              </Button>
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => setDeleteReqTarget(req)}
                                title="Delete"
                                aria-label={`Delete ${req.name}`}
                              >
                                <Trash2 size={13} />
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      <Modal
        open={showCreateModal || Boolean(editingCollection)}
        title={editingCollection ? 'Edit Collection' : 'New API Collection'}
        onClose={() => {
          setShowCreateModal(false);
          setEditingCollection(null);
        }}
        maxWidth={480}
      >
        <CollectionFormModal
          initial={editingCollection}
          onSave={handleSaveCollection}
          onCancel={() => {
            setShowCreateModal(false);
            setEditingCollection(null);
          }}
          saving={saving}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Collection"
        message={
          deleteTarget
            ? `Delete collection "${deleteTarget.name}" and its folders/saved requests?`
            : ''
        }
        detail="All requests saved inside this collection will be removed."
        confirmLabel="Delete Collection"
        busy={deleting}
        onConfirm={handleConfirmDeleteCollection}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(deleteReqTarget)}
        title="Delete Saved Request"
        message={deleteReqTarget ? `Delete "${deleteReqTarget.name}"?` : ''}
        confirmLabel="Delete Request"
        busy={deleting}
        onConfirm={handleDeleteReq}
        onCancel={() => setDeleteReqTarget(null)}
      />
    </div>
  );
}
