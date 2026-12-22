import { ArrowUp, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createTag,
  deleteTag,
  fetchRemote,
  fetchRepositoryOverview,
  fetchTags,
  pushTag,
} from '../../services/gitService';

function CreateTagForm({ onClose, onSubmit }) {
  const [name, setName] = useState('');
  const [target, setTarget] = useState('');
  const [message, setMessage] = useState('');
  const [annotated, setAnnotated] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Tag name is required.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit({
        name: name.trim(),
        target: target.trim() || null,
        message: message.trim() || null,
        annotated,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create tag.');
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
      <div className="ds-form__field">
        <label htmlFor="tag-name">Tag Name</label>
        <input
          id="tag-name"
          type="text"
          className="ds-input mono"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="v0.1.0"
          required
        />
      </div>
      <div className="ds-form__field">
        <label htmlFor="tag-target">Target Commit / Branch (optional)</label>
        <input
          id="tag-target"
          type="text"
          className="ds-input mono"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder="HEAD"
        />
      </div>
      <label className="ds-checkbox">
        <input
          type="checkbox"
          checked={annotated}
          onChange={(e) => setAnnotated(e.target.checked)}
        />
        <span>Create annotated tag</span>
      </label>
      {annotated && (
        <div className="ds-form__field">
          <label htmlFor="tag-msg">Tag Message</label>
          <input
            id="tag-msg"
            type="text"
            className="ds-input"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Release notes or summary"
          />
        </div>
      )}
      <p className="ds-muted-text">Tags are created locally and are not pushed automatically.</p>
      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={busy}>
          {busy ? 'Creating...' : 'Create Tag'}
        </Button>
      </div>
    </form>
  );
}

export function GitTagsPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [tags, setTags] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [pushTarget, setPushTarget] = useState(null);
  const [pushBusy, setPushBusy] = useState(false);
  const [fetchingTags, setFetchingTags] = useState(false);

  const reloadTags = useCallback(async () => {
    setError(null);
    try {
      const [ov, tagList] = await Promise.all([
        fetchRepositoryOverview(repositoryId),
        fetchTags(repositoryId),
      ]);
      setRepository(ov.repository);
      setTags(tagList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load tags.');
    } finally {
      setLoading(false);
    }
  }, [repositoryId]);

  useEffect(() => {
    let active = true;
    Promise.all([fetchRepositoryOverview(repositoryId), fetchTags(repositoryId)])
      .then(([ov, tagList]) => {
        if (!active) return;
        setRepository(ov.repository);
        setTags(tagList);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load tags.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleCreate = async (payload) => {
    const next = await createTag(repositoryId, payload);
    setTags(next);
    setNotice(`Created local tag '${payload.name}'.`);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleteBusy(true);
    try {
      const next = await deleteTag(repositoryId, deleteTarget.name);
      setTags(next);
      setNotice(`Deleted local tag '${deleteTarget.name}'.`);
      setDeleteTarget(null);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to delete tag.');
      setDeleteTarget(null);
    } finally {
      setDeleteBusy(false);
    }
  };

  const handleFetchTags = async () => {
    setFetchingTags(true);
    setNotice(null);
    try {
      await fetchRemote(repositoryId, { all_remotes: true, tags: true });
      await reloadTags();
      setNotice('Fetched remote tags.');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to fetch remote tags.');
    } finally {
      setFetchingTags(false);
    }
  };

  const handleConfirmPushTag = async () => {
    if (!pushTarget) return;
    setPushBusy(true);
    try {
      const res = await pushTag(repositoryId, pushTarget.name, { remote: 'origin', confirm: true });
      setNotice(res.output);
      setPushTarget(null);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to push tag.');
      setPushTarget(null);
    } finally {
      setPushBusy(false);
    }
  };

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadTags}
      />

      <div className="ds-projects__toolbar">
        <div className="ds-muted-text">Inspect, create, push, and remove repository tags.</div>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button variant="secondary" size="md" onClick={handleFetchTags} disabled={fetchingTags}>
            <RefreshCw size={14} className={fetchingTags ? 'ds-spin' : ''} />
            <span>{fetchingTags ? 'Fetching Tags...' : 'Fetch Tags'}</span>
          </Button>
          <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
            <Plus size={14} />
            <span>Create Tag</span>
          </Button>
        </div>
      </div>

      {notice && (
        <div className="ds-notice" role="status">
          <span>{notice}</span>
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

      <Card title="Tags" subtitle={`${tags.length} tag(s)`}>
        {loading ? (
          <div className="ds-projects__state">Loading tags...</div>
        ) : tags.length === 0 ? (
          <div className="ds-projects__state">No tags found in this repository.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Tag</th>
                  <th>Type</th>
                  <th>Target</th>
                  <th>Message</th>
                  <th>Tagger</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {tags.map((tag) => (
                  <tr key={tag.name}>
                    <td className="mono">{tag.name}</td>
                    <td>
                      <Badge variant={tag.is_annotated ? 'active' : 'muted'}>
                        {tag.is_annotated ? 'Annotated' : 'Lightweight'}
                      </Badge>
                    </td>
                    <td className="mono">{tag.target_hash || '—'}</td>
                    <td>{tag.message || '—'}</td>
                    <td className="mono">{tag.tagger || '—'}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 4 }}>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setPushTarget(tag)}
                          aria-label={`Push tag ${tag.name}`}
                          title="Push tag to origin"
                        >
                          <ArrowUp size={13} />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setDeleteTarget(tag)}
                          aria-label={`Delete tag ${tag.name}`}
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
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Local Tag">
        {createOpen && (
          <CreateTagForm onClose={() => setCreateOpen(false)} onSubmit={handleCreate} />
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Local Tag"
        message={deleteTarget ? `Delete local tag '${deleteTarget.name}'?` : 'Delete tag?'}
        detail="Deleting a local tag removes the tag reference from this repository. Remote tags are not deleted."
        confirmLabel="Delete Tag"
        busy={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(pushTarget)}
        title="Push Tag to Remote"
        message={pushTarget ? `Push tag '${pushTarget.name}' to remote 'origin'?` : 'Push tag?'}
        detail="Existing remote tags are never overwritten automatically."
        confirmLabel="Push Tag"
        busy={pushBusy}
        onConfirm={handleConfirmPushTag}
        onCancel={() => setPushTarget(null)}
      />
    </div>
  );
}
