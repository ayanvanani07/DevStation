import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitBranch,
  GitCompare,
  Plus,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { BranchList } from '../../components/git/BranchList';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  checkoutBranch,
  createBranch,
  deleteBranch,
  fetchBranches,
  fetchRepositoryOverview,
  renameBranch,
} from '../../services/gitService';
import './GitRepository.css';

function CreateBranchForm({ onClose, onSubmit }) {
  const [name, setName] = useState('');
  const [startPoint, setStartPoint] = useState('');
  const [checkout, setCheckout] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Branch name is required.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit({
        name: name.trim(),
        start_point: startPoint.trim() || null,
        checkout,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create branch.');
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
        <label htmlFor="new-branch-name">Branch Name</label>
        <input
          id="new-branch-name"
          type="text"
          className="ds-input mono"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="feature/auth-flow"
          required
        />
      </div>
      <div className="ds-form__field">
        <label htmlFor="new-branch-start">Start Point (optional branch or commit hash)</label>
        <input
          id="new-branch-start"
          type="text"
          className="ds-input mono"
          value={startPoint}
          onChange={(e) => setStartPoint(e.target.value)}
          placeholder="HEAD"
        />
      </div>
      <label className="ds-checkbox">
        <input
          type="checkbox"
          checked={checkout}
          onChange={(e) => setCheckout(e.target.checked)}
        />
        <span>Checkout new branch immediately</span>
      </label>
      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={busy}>
          {busy ? 'Creating...' : 'Create Branch'}
        </Button>
      </div>
    </form>
  );
}

function RenameBranchForm({ branch, onClose, onSubmit }) {
  const [newName, setNewName] = useState(branch.name);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!newName.trim()) {
      setError('New branch name is required.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit(branch.name, newName.trim());
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to rename branch.');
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
        <label htmlFor="rename-branch-input">New Name for &ldquo;{branch.name}&rdquo;</label>
        <input
          id="rename-branch-input"
          type="text"
          className="ds-input mono"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          required
        />
      </div>
      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={busy}>
          {busy ? 'Renaming...' : 'Rename Branch'}
        </Button>
      </div>
    </form>
  );
}

export function GitBranchesPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [branchData, setBranchData] = useState(null);
  const [compareBase, setCompareBase] = useState('');
  const [compareTarget, setCompareTarget] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [noticeTone, setNoticeTone] = useState('info');

  const [createOpen, setCreateOpen] = useState(false);
  const [renameTarget, setRenameTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [forceDelete, setForceDelete] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

  const reloadBranches = useCallback(async () => {
    setError(null);
    try {
      const [ov, br] = await Promise.all([
        fetchRepositoryOverview(repositoryId),
        fetchBranches(repositoryId, { compareBase, compareTarget }),
      ]);
      setRepository(ov.repository);
      setBranchData(br);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load branches.');
    } finally {
      setLoading(false);
    }
  }, [repositoryId, compareBase, compareTarget]);

  useEffect(() => {
    let active = true;
    Promise.all([fetchRepositoryOverview(repositoryId), fetchBranches(repositoryId)])
      .then(([ov, br]) => {
        if (!active) return;
        setRepository(ov.repository);
        setBranchData(br);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load branches.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleCheckout = async (name) => {
    setNotice(null);
    try {
      const next = await checkoutBranch(repositoryId, name);
      setBranchData(next);
      setRepository((prev) => (prev ? { ...prev, current_branch: next.current_branch } : prev));
      pushNotice(`Checked out branch '${name}'.`, 'success');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Checkout failed.', 'error');
    }
  };

  const handleCreate = async (payload) => {
    const next = await createBranch(repositoryId, payload);
    setBranchData(next);
    setRepository((prev) => (prev ? { ...prev, current_branch: next.current_branch } : prev));
    pushNotice(`Created branch '${payload.name}'.`, 'success');
  };

  const handleRename = async (oldName, newName) => {
    const next = await renameBranch(repositoryId, oldName, newName);
    setBranchData(next);
    setRepository((prev) => (prev ? { ...prev, current_branch: next.current_branch } : prev));
    pushNotice(`Renamed '${oldName}' to '${newName}'.`, 'success');
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    const targetName = deleteTarget.name;
    setDeleteBusy(true);
    try {
      const next = await deleteBranch(repositoryId, targetName, forceDelete);
      setBranchData(next);
      setDeleteTarget(null);
      setForceDelete(false);
      pushNotice(`Deleted local branch '${targetName}'.`, 'success');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to delete branch.', 'error');
      setDeleteTarget(null);
      setForceDelete(false);
    } finally {
      setDeleteBusy(false);
    }
  };

  const handleCompare = async (e) => {
    e.preventDefault();
    if (!compareBase || !compareTarget) return;
    try {
      const next = await fetchBranches(repositoryId, { compareBase, compareTarget });
      setBranchData(next);
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to compare branches.', 'error');
    }
  };

  const allBranches = branchData?.branches || [];
  const localBranches = allBranches.filter((b) => !b.is_remote);
  const remoteBranches = allBranches.filter((b) => b.is_remote);

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadBranches}
      />

      {!loading && branchData && (
        <div className="ds-git-summary-strip">
          <span className="ds-git-summary-pill is-active mono">
            <GitBranch size={12} aria-hidden="true" />
            <span>{branchData.current_branch || 'HEAD'}</span>
          </span>
          <span className="ds-git-summary-pill">
            <strong>{localBranches.length}</strong> Local
          </span>
          <span className="ds-git-summary-pill is-info">
            <strong>{remoteBranches.length}</strong> Remote
          </span>
        </div>
      )}

      <div className="ds-git-subtoolbar">
        <form className="ds-git-subtoolbar__group" onSubmit={handleCompare}>
          <select
            className="ds-input ds-git-select mono"
            value={compareBase}
            onChange={(e) => setCompareBase(e.target.value)}
            aria-label="Compare base branch"
          >
            <option value="">Base branch...</option>
            {allBranches.map((b) => (
              <option key={`base-${b.name}`} value={b.name}>
                {b.name}
              </option>
            ))}
          </select>
          <ArrowRight size={14} className="ds-git-compare-arrow" aria-hidden="true" />
          <select
            className="ds-input ds-git-select mono"
            value={compareTarget}
            onChange={(e) => setCompareTarget(e.target.value)}
            aria-label="Compare target branch"
          >
            <option value="">Target branch...</option>
            {allBranches.map((b) => (
              <option key={`target-${b.name}`} value={b.name}>
                {b.name}
              </option>
            ))}
          </select>
          <Button
            type="submit"
            variant="secondary"
            size="sm"
            disabled={!compareBase || !compareTarget}
          >
            <GitCompare size={13} />
            <span>Compare</span>
          </Button>
        </form>

        <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
          <Plus size={14} />
          <span>Create Branch</span>
        </Button>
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
              <GitBranch size={15} />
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

      {branchData?.comparison && (
        <Card
          title={`Compare ${branchData.comparison.base}..${branchData.comparison.target}`}
          subtitle={`${branchData.comparison.ahead_commits.length} commit(s) ahead`}
          action={
            <div className="ds-git-subtoolbar__group">
              <Badge variant="active">
                {branchData.comparison.ahead_commits.length} ahead
              </Badge>
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  setBranchData((prev) => (prev ? { ...prev, comparison: null } : prev))
                }
              >
                <X size={13} />
                <span>Clear</span>
              </Button>
            </div>
          }
        >
          <pre className="ds-git-compare-stat mono">
            {branchData.comparison.diff_stat || 'No file differences between selected branches.'}
          </pre>
        </Card>
      )}

      <Card
        title="Branches"
        subtitle={`Current branch: ${branchData?.current_branch || 'HEAD'} (${localBranches.length} local · ${remoteBranches.length} remote)`}
      >
        {loading ? (
          <div className="ds-git-skeleton-stack" aria-label="Loading branches">
            <div className="ds-git-skeleton-block is-tall" />
          </div>
        ) : (
          <BranchList
            branches={allBranches}
            onCheckout={handleCheckout}
            onRename={(b) => setRenameTarget(b)}
            onDelete={(b) => {
              setForceDelete(false);
              setDeleteTarget(b);
            }}
          />
        )}
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Local Branch">
        {createOpen && (
          <CreateBranchForm onClose={() => setCreateOpen(false)} onSubmit={handleCreate} />
        )}
      </Modal>

      <Modal
        open={Boolean(renameTarget)}
        onClose={() => setRenameTarget(null)}
        title="Rename Branch"
      >
        {renameTarget && (
          <RenameBranchForm
            branch={renameTarget}
            onClose={() => setRenameTarget(null)}
            onSubmit={handleRename}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Local Branch"
        message={deleteTarget ? `Delete local branch '${deleteTarget.name}'?` : 'Delete branch?'}
        detail={
          <label className="ds-git-danger-callout">
            <input
              type="checkbox"
              checked={forceDelete}
              onChange={(e) => setForceDelete(e.target.checked)}
            />
            <span>Force delete (-D) even if branch has unmerged commits</span>
          </label>
        }
        confirmLabel="Delete Branch"
        busy={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => {
          setDeleteTarget(null);
          setForceDelete(false);
        }}
      />
    </div>
  );
}
