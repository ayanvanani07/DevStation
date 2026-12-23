import {
  AlertTriangle,
  ArrowUp,
  Check,
  CheckCircle2,
  Copy,
  Info,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Tag,
  Trash2,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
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
import './GitRepository.css';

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
        message: annotated ? message.trim() || null : null,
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
        <div className="ds-form__error ds-git-form-error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-form__field">
        <label>Tag Type</label>
        <div className="ds-git-tag-segmented" role="radiogroup" aria-label="Tag type">
          <button
            type="button"
            role="radio"
            aria-checked={annotated}
            className={`ds-git-tag-seg-btn ${annotated ? 'is-active' : ''}`}
            onClick={() => setAnnotated(true)}
          >
            Annotated
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={!annotated}
            className={`ds-git-tag-seg-btn ${!annotated ? 'is-active' : ''}`}
            onClick={() => setAnnotated(false)}
          >
            Lightweight
          </button>
        </div>
      </div>

      <div className="ds-form__grid">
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
      </div>

      {annotated && (
        <div className="ds-form__field">
          <label htmlFor="tag-msg">Tag Message</label>
          <textarea
            id="tag-msg"
            className="ds-input ds-textarea"
            rows={2}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Release notes or summary..."
          />
        </div>
      )}

      <div className="ds-git-tag-note">
        <Info size={13} aria-hidden="true" />
        <span>Tags are created locally and are not pushed to remotes automatically.</span>
      </div>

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
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('all'); // all | annotated | lightweight
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [noticeTone, setNoticeTone] = useState('info');

  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [pushTarget, setPushTarget] = useState(null);
  const [pushBusy, setPushBusy] = useState(false);
  const [fetchingTags, setFetchingTags] = useState(false);
  const [copiedTag, setCopiedTag] = useState(null);
  const copyTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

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

  const stats = useMemo(() => {
    const annotated = tags.filter((t) => Boolean(t.is_annotated)).length;
    return {
      total: tags.length,
      annotated,
      lightweight: tags.length - annotated,
    };
  }, [tags]);

  const filteredTags = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tags.filter((tag) => {
      if (typeFilter === 'annotated' && !tag.is_annotated) return false;
      if (typeFilter === 'lightweight' && tag.is_annotated) return false;
      if (!q) return true;
      return `${tag.name} ${tag.target_hash || ''} ${tag.message || ''} ${tag.tagger || ''}`
        .toLowerCase()
        .includes(q);
    });
  }, [tags, search, typeFilter]);

  const hasFilters = Boolean(search.trim() || typeFilter !== 'all');

  const handleCopyHash = (hash, tagName) => {
    if (!hash) return;
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(hash).catch(() => {});
    }
    setCopiedTag(tagName);
    if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => setCopiedTag(null), 1400);
  };

  const handleCreate = async (payload) => {
    const next = await createTag(repositoryId, payload);
    setTags(next);
    pushNotice(`Created local tag '${payload.name}'.`, 'success');
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    const targetName = deleteTarget.name;
    setDeleteBusy(true);
    try {
      const next = await deleteTag(repositoryId, targetName);
      setTags(next);
      pushNotice(`Deleted local tag '${targetName}'.`, 'success');
      setDeleteTarget(null);
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to delete tag.', 'error');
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
      pushNotice('Fetched remote tags.', 'success');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to fetch remote tags.', 'error');
    } finally {
      setFetchingTags(false);
    }
  };

  const handleConfirmPushTag = async () => {
    if (!pushTarget) return;
    setPushBusy(true);
    try {
      const res = await pushTag(repositoryId, pushTarget.name, { remote: 'origin', confirm: true });
      pushNotice(res.output, 'success');
      setPushTarget(null);
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to push tag.', 'error');
      setPushTarget(null);
    } finally {
      setPushBusy(false);
    }
  };

  const handleResetFilters = () => {
    setSearch('');
    setTypeFilter('all');
  };

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadTags}
      />

      {!loading && (
        <div className="ds-git-summary-strip">
          <span className="ds-git-summary-pill">
            <Tag size={12} aria-hidden="true" />
            <strong>{stats.total}</strong> Total Tag{stats.total === 1 ? '' : 's'}
          </span>
          <span className="ds-git-summary-pill is-info">
            <strong>{stats.annotated}</strong> Annotated
          </span>
          <span className="ds-git-summary-pill">
            <strong>{stats.lightweight}</strong> Lightweight
          </span>
        </div>
      )}

      <div className="ds-git-tag-toolbar">
        <div className="ds-git-tag-toolbar__main">
          <div className="ds-git-tag-search-wrap">
            <Search size={14} className="ds-git-tag-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-git-tag-search-input"
              placeholder="Search tags by name, hash, message, or tagger..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search tags"
            />
            {search && (
              <button
                type="button"
                className="ds-git-tag-search-clear"
                onClick={() => setSearch('')}
                aria-label="Clear tag search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="ds-git-subtoolbar__group">
            <Button
              variant="secondary"
              size="md"
              onClick={handleFetchTags}
              disabled={fetchingTags}
            >
              <RefreshCw size={14} className={fetchingTags ? 'ds-spin' : ''} />
              <span>{fetchingTags ? 'Fetching Tags...' : 'Fetch Tags'}</span>
            </Button>
            <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
              <Plus size={14} />
              <span>Create Tag</span>
            </Button>
          </div>
        </div>

        <div className="ds-git-tag-toolbar__sub">
          <div className="ds-git-subtoolbar__group">
            <div className="ds-git-tag-segmented" role="group" aria-label="Filter tags by type">
              {[
                { id: 'all', label: 'All' },
                { id: 'annotated', label: 'Annotated' },
                { id: 'lightweight', label: 'Lightweight' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`ds-git-tag-seg-btn ${typeFilter === opt.id ? 'is-active' : ''}`}
                  onClick={() => setTypeFilter(opt.id)}
                  aria-pressed={typeFilter === opt.id}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {hasFilters && (
              <Button variant="ghost" size="sm" onClick={handleResetFilters}>
                <RotateCcw size={12} />
                <span>Clear</span>
              </Button>
            )}
          </div>

          {!loading && (
            <span className="ds-git-tag-count">
              {filteredTags.length === tags.length
                ? `${tags.length} tag${tags.length === 1 ? '' : 's'}`
                : `${filteredTags.length} of ${tags.length} shown`}
            </span>
          )}
        </div>
      </div>

      {notice && (
        <div
          className={`ds-git-banner is-${noticeTone}`}
          role={noticeTone === 'error' ? 'alert' : 'status'}
        >
          <span className="ds-git-banner__main">
            {noticeTone === 'error' ? (
              <AlertTriangle size={15} />
            ) : noticeTone === 'success' ? (
              <CheckCircle2 size={15} />
            ) : (
              <Info size={15} />
            )}
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-git-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {error && (
        <div className="ds-git-banner is-error" role="alert">
          <span className="ds-git-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
        </div>
      )}

      <Card
        title="Tags"
        subtitle={`${stats.total} tag${stats.total === 1 ? '' : 's'} (${stats.annotated} annotated · ${stats.lightweight} lightweight)`}
      >
        {loading ? (
          <div className="ds-git-skeleton-stack" aria-label="Loading tags">
            <div className="ds-git-skeleton-block" />
          </div>
        ) : filteredTags.length === 0 ? (
          <div className="ds-git-empty">
            <span className="ds-git-empty__icon" aria-hidden="true">
              <Tag size={18} />
            </span>
            <p>
              {tags.length === 0
                ? 'No tags found in this repository yet. Create a local release tag or fetch tags from remotes.'
                : 'No tags match your current search or filter.'}
            </p>
            {tags.length === 0 ? (
              <div className="ds-git-subtoolbar__group">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleFetchTags}
                  disabled={fetchingTags}
                >
                  <RefreshCw size={12} className={fetchingTags ? 'ds-spin' : ''} />
                  <span>Fetch Tags</span>
                </Button>
                <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
                  <Plus size={12} />
                  <span>Create Tag</span>
                </Button>
              </div>
            ) : (
              <Button variant="secondary" size="sm" onClick={handleResetFilters}>
                <RotateCcw size={12} />
                <span>Clear Filters</span>
              </Button>
            )}
          </div>
        ) : (
          <div className="ds-git-table-scroll">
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
                {filteredTags.map((tag) => {
                  const isCopied = copiedTag === tag.name;
                  return (
                    <tr key={tag.name} className="ds-git-table-row">
                      <td>
                        <span
                          className={`ds-git-tag-chip mono ${
                            tag.is_annotated ? 'is-annotated' : ''
                          }`}
                        >
                          <Tag size={11} aria-hidden="true" />
                          <span>{tag.name}</span>
                        </span>
                      </td>
                      <td>
                        <Badge variant={tag.is_annotated ? 'active' : 'muted'}>
                          {tag.is_annotated ? 'Annotated' : 'Lightweight'}
                        </Badge>
                      </td>
                      <td>
                        {tag.target_hash ? (
                          <div className="ds-git-tag-hash-wrap">
                            <span className="ds-git-tag-hash mono">{tag.target_hash}</span>
                            <button
                              type="button"
                              className={`ds-git-tag-copy-btn ${isCopied ? 'is-copied' : ''}`}
                              onClick={() => handleCopyHash(tag.target_hash, tag.name)}
                              title={`Copy hash ${tag.target_hash}`}
                              aria-label={`Copy hash for tag ${tag.name}`}
                            >
                              {isCopied ? <Check size={12} /> : <Copy size={12} />}
                            </button>
                          </div>
                        ) : (
                          <span className="ds-muted-text">—</span>
                        )}
                      </td>
                      <td>
                        <div className="ds-git-tag-msg" title={tag.message || undefined}>
                          {tag.message || <span className="ds-muted-text">—</span>}
                        </div>
                      </td>
                      <td className="mono ds-git-section-meta">{tag.tagger || '—'}</td>
                      <td>
                        <div className="ds-git-tag-actions">
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ds-git-tag-push-btn"
                            onClick={() => setPushTarget(tag)}
                            aria-label={`Push tag ${tag.name}`}
                            title="Push tag to origin"
                          >
                            <ArrowUp size={13} />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ds-git-tag-delete-btn"
                            onClick={() => setDeleteTarget(tag)}
                            aria-label={`Delete tag ${tag.name}`}
                            title="Delete local tag"
                          >
                            <Trash2 size={13} />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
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
