import { Plus } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { RemoteList } from '../../components/git/RemoteList';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  addRemote,
  fetchRemote,
  fetchRemotes,
  fetchRepositoryOverview,
  removeRemote,
  updateRemote,
} from '../../services/gitService';

function RemoteForm({ mode, initialRemote, onClose, onSubmit }) {
  const [name, setName] = useState(initialRemote?.name || '');
  const [url, setUrl] = useState(initialRemote?.fetch_url || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!url.trim() || (mode === 'create' && !name.trim())) {
      setError('Remote name and URL are required.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (mode === 'create') {
        await onSubmit({ name: name.trim(), url: url.trim() });
      } else {
        await onSubmit(initialRemote.name, url.trim());
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save remote.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}
      {mode === 'create' && (
        <div className="ds-form__field">
          <label htmlFor="remote-name">Remote Name</label>
          <input
            id="remote-name"
            type="text"
            className="ds-input mono"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="origin"
            required
          />
        </div>
      )}
      <div className="ds-form__field">
        <label htmlFor="remote-url">Remote URL</label>
        <input
          id="remote-url"
          type="text"
          className="ds-input mono"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/user/repo.git"
          required
        />
      </div>
      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={busy}>
          {busy ? 'Saving...' : mode === 'create' ? 'Add Remote' : 'Update URL'}
        </Button>
      </div>
    </form>
  );
}

export function GitRemotesPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [remotes, setRemotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [addOpen, setAddOpen] = useState(false);
  const [editTarget, setEditTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const reloadRemotes = useCallback(async () => {
    setError(null);
    try {
      const [ov, remList] = await Promise.all([
        fetchRepositoryOverview(repositoryId),
        fetchRemotes(repositoryId),
      ]);
      setRepository(ov.repository);
      setRemotes(remList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load remotes.');
    } finally {
      setLoading(false);
    }
  }, [repositoryId]);

  useEffect(() => {
    let active = true;
    Promise.all([fetchRepositoryOverview(repositoryId), fetchRemotes(repositoryId)])
      .then(([ov, remList]) => {
        if (!active) return;
        setRepository(ov.repository);
        setRemotes(remList);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load remotes.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleAdd = async (payload) => {
    const next = await addRemote(repositoryId, payload);
    setRemotes(next);
    setNotice(`Added remote '${payload.name}'.`);
  };

  const handleUpdate = async (name, url) => {
    const next = await updateRemote(repositoryId, name, url);
    setRemotes(next);
    setNotice(`Updated URL for '${name}'.`);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleteBusy(true);
    try {
      const next = await removeRemote(repositoryId, deleteTarget.name);
      setRemotes(next);
      setNotice(`Removed remote '${deleteTarget.name}'.`);
      setDeleteTarget(null);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to remove remote.');
      setDeleteTarget(null);
    } finally {
      setDeleteBusy(false);
    }
  };

  const handleFetch = async (remoteName) => {
    setNotice(null);
    try {
      const res = await fetchRemote(repositoryId, { remote: remoteName, all_remotes: false });
      setNotice(res.output);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : `Failed to fetch ${remoteName}.`);
    }
  };

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadRemotes}
      />

      <div className="ds-projects__toolbar">
        <div className="ds-muted-text">
          Supports GitHub, GitLab, Bitbucket, and generic Git remotes. Embedded URL credentials are redacted.
        </div>
        <Button variant="primary" size="md" onClick={() => setAddOpen(true)}>
          <Plus size={14} />
          <span>Add Remote</span>
        </Button>
      </div>

      {notice && (
        <div className="ds-notice" role="status">
          <span className="mono">{notice}</span>
          <button type="button" className="ds-notice__close" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}

      <Card title="Configured Remotes" subtitle={`${remotes.length} remote(s)`}>
        {loading ? (
          <div className="ds-projects__state">Loading remotes...</div>
        ) : (
          <RemoteList
            remotes={remotes}
            onFetchRemote={handleFetch}
            onEditRemote={(r) => setEditTarget(r)}
            onDeleteRemote={(r) => setDeleteTarget(r)}
          />
        )}
      </Card>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add Remote">
        {addOpen && (
          <RemoteForm mode="create" onClose={() => setAddOpen(false)} onSubmit={handleAdd} />
        )}
      </Modal>

      <Modal
        open={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        title="Edit Remote URL"
      >
        {editTarget && (
          <RemoteForm
            mode="edit"
            initialRemote={editTarget}
            onClose={() => setEditTarget(null)}
            onSubmit={handleUpdate}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove Remote"
        message={deleteTarget ? `Remove remote '${deleteTarget.name}'?` : 'Remove remote?'}
        detail="Only the remote alias is removed from local Git config. Remote server repositories are not affected."
        confirmLabel="Remove Remote"
        busy={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
