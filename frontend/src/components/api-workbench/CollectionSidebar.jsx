import { Copy, Folder, FolderPlus, Plus, Search, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './CollectionSidebar.css';

export function CollectionSidebar({
  collections,
  standaloneRequests,
  selectedRequestId,
  search,
  onSearchChange,
  onSelectRequest,
  onNewRequest,
  onCreateCollection,
  onCreateFolder,
  onDuplicateRequest,
  onDeleteRequest,
}) {
  const [newColName, setNewColName] = useState('');
  const [addingFolderColId, setAddingFolderColId] = useState(null);
  const [newFolderName, setNewFolderName] = useState('');

  const handleQuickCreateCollection = async (e) => {
    e.preventDefault();
    if (!newColName.trim()) return;
    await onCreateCollection(newColName.trim());
    setNewColName('');
  };

  const handleQuickCreateFolder = async (e, collectionId) => {
    e.preventDefault();
    if (!newFolderName.trim()) return;
    await onCreateFolder(collectionId, newFolderName.trim());
    setNewFolderName('');
    setAddingFolderColId(null);
  };

  return (
    <aside className="ds-col-sidebar" aria-label="API Collections">
      <div className="ds-col-sidebar__top">
        <div className="ds-col-sidebar__header">
          <span className="ds-section-heading">Collections</span>
          <Button variant="secondary" size="sm" onClick={onNewRequest}>
            <Plus size={12} />
            <span>New</span>
          </Button>
        </div>

        <div className="ds-projects__search-wrap">
          <Search size={13} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search collections & requests..."
            aria-label="Search API collections"
          />
        </div>

        <form className="ds-col-sidebar__quick-add" onSubmit={handleQuickCreateCollection}>
          <input
            type="text"
            className="ds-input"
            value={newColName}
            onChange={(e) => setNewColName(e.target.value)}
            placeholder="New collection name..."
            aria-label="New collection name"
          />
          <Button type="submit" variant="secondary" size="sm" disabled={!newColName.trim()}>
            Add
          </Button>
        </form>
      </div>

      <div className="ds-col-sidebar__tree">
        {collections.map((col) => {
          const rootRequests = (col.requests || []).filter((r) => !r.folder_id);
          return (
            <div key={col.id} className="ds-col-group">
              <div className="ds-col-group__head">
                <span className="ds-col-group__title">{col.name}</span>
                <button
                  type="button"
                  className="ds-sidebar__collapse-btn"
                  onClick={() =>
                    setAddingFolderColId(addingFolderColId === col.id ? null : col.id)
                  }
                  title={`Add folder to ${col.name}`}
                  aria-label={`Add folder to ${col.name}`}
                >
                  <FolderPlus size={13} />
                </button>
              </div>

              {addingFolderColId === col.id && (
                <form
                  className="ds-col-sidebar__quick-add"
                  onSubmit={(e) => handleQuickCreateFolder(e, col.id)}
                >
                  <input
                    type="text"
                    className="ds-input"
                    value={newFolderName}
                    onChange={(e) => setNewFolderName(e.target.value)}
                    placeholder="Folder name..."
                  />
                  <Button type="submit" variant="secondary" size="sm">
                    Add
                  </Button>
                </form>
              )}

              {(col.folders || []).map((folder) => {
                const folderRequests = (col.requests || []).filter(
                  (r) => r.folder_id === folder.id
                );
                return (
                  <div key={folder.id} className="ds-col-folder">
                    <div className="ds-col-folder__label">
                      <Folder size={12} />
                      <span>{folder.name}</span>
                    </div>
                    {folderRequests.map((req) => (
                      <SavedRequestRow
                        key={req.id}
                        req={req}
                        selected={selectedRequestId === req.id}
                        onSelect={() => onSelectRequest(req)}
                        onDuplicate={() => onDuplicateRequest(req.id)}
                        onDelete={() => onDeleteRequest(req)}
                      />
                    ))}
                  </div>
                );
              })}

              {rootRequests.map((req) => (
                <SavedRequestRow
                  key={req.id}
                  req={req}
                  selected={selectedRequestId === req.id}
                  onSelect={() => onSelectRequest(req)}
                  onDuplicate={() => onDuplicateRequest(req.id)}
                  onDelete={() => onDeleteRequest(req)}
                />
              ))}
            </div>
          );
        })}

        {standaloneRequests.length > 0 && (
          <div className="ds-col-group">
            <div className="ds-col-group__head">
              <span className="ds-col-group__title">Saved Requests</span>
            </div>
            {standaloneRequests.map((req) => (
              <SavedRequestRow
                key={req.id}
                req={req}
                selected={selectedRequestId === req.id}
                onSelect={() => onSelectRequest(req)}
                onDuplicate={() => onDuplicateRequest(req.id)}
                onDelete={() => onDeleteRequest(req)}
              />
            ))}
          </div>
        )}

        {collections.length === 0 && standaloneRequests.length === 0 && (
          <div className="ds-kv-editor__empty">No saved collections or requests yet.</div>
        )}
      </div>
    </aside>
  );
}

function SavedRequestRow({ req, selected, onSelect, onDuplicate, onDelete }) {
  return (
    <div className={`ds-col-req ${selected ? 'is-selected' : ''}`}>
      <button type="button" className="ds-col-req__btn" onClick={onSelect}>
        <Badge variant="muted">
          <span className="mono">{req.method}</span>
        </Badge>
        <span className="ds-col-req__name">{req.name}</span>
      </button>
      <div className="ds-col-req__actions">
        <button
          type="button"
          className="ds-col-req__icon-btn"
          onClick={onDuplicate}
          title="Duplicate request"
          aria-label={`Duplicate ${req.name}`}
        >
          <Copy size={12} />
        </button>
        <button
          type="button"
          className="ds-col-req__icon-btn"
          onClick={onDelete}
          title="Delete request"
          aria-label={`Delete ${req.name}`}
        >
          <Trash2 size={12} />
        </button>
      </div>
    </div>
  );
}
