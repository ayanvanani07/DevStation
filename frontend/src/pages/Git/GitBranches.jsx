import { GitCompare, Plus } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { BranchList } from '../../components/git/BranchList';
import { GitNavTabs } from '../../components/git/GitNavTabs';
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
        <div className="ds-form__error" role="alert">
          {error}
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
        <div className="ds-form__error" role="alert">
          {error}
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

  const [createOpen, setCreateOpen] = useState(false);
  const [renameTarget, setRenameTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [forceDelete, setForceDelete] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);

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
      setNotice(`Checked out branch '${name}'.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Checkout failed.');
    }
  };

  const handleCreate = async (payload) => {
    const next = await createBranch(repositoryId, payload);
    setBranchData(next);
    setRepository((prev) => (prev ? { ...prev, current_branch: next.current_branch } : prev));
    setNotice(`Created branch '${payload.name}'.`);
  };

  const handleRename = async (oldName, newName) => {
    const next = await renameBranch(repositoryId, oldName, newName);
    setBranchData(next);
    setRepository((prev) => (prev ? { ...prev, current_branch: next.current_branch } : prev));
    setNotice(`Renamed '${oldName}' to '${newName}'.`);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleteBusy(true);
    try {
      const next = await deleteBranch(repositoryId, deleteTarget.name, forceDelete);
      setBranchData(next);
      setDeleteTarget(null);
      setForceDelete(false);
      setNotice(`Deleted local branch '${deleteTarget.name}'.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to delete branch.');
      setDeleteTarget(null);
      setForceDelete(false);
    } finally {
      setDeleteBusy(false);
    }
  };

  const handleCompare = async (e) => {
    e.preventDefault();
    if (!compareBase || !compareTarget) return;
    const next = await fetchBranches(repositoryId, { compareBase, compareTarget });
    setBranchData(next);
  };

  const localBranches = (branchData?.branches || []).filter((b) => !b.is_remote);

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadBranches}
      />

      <div className="ds-projects__toolbar">
        <form className="ds-projects__controls" onSubmit={handleCompare}>
          <select
            className="ds-input ds-projects__select"
            value={compareBase}
            onChange={(e) => setCompareBase(e.target.value)}
            aria-label="Compare base branch"
          >
            <option value="">Base branch...</option>
            {(branchData?.branches || []).map((b) => (
              <option key={`base-${b.name}`} value={b.name}>
                {b.name}
              </option>
            ))}
          </select>
          <select
            className="ds-input ds-projects__select"
            value={compareTarget}
            onChange={(e) => setCompareTarget(e.target.value)}
            aria-label="Compare target branch"
          >
            <option value="">Target branch...</option>
            {(branchData?.branches || []).map((b) => (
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

      {branchData?.comparison && (
        <Card
          title={`Compare ${branchData.comparison.base}..${branchData.comparison.target}`}
          subtitle={`${branchData.comparison.ahead_commits.length} commit(s) ahead`}
        >
          <pre className="ds-browser__code mono">
            {branchData.comparison.diff_stat || 'No file differences between selected branches.'}
          </pre>
        </Card>
      )}

      <Card
        title="Branches"
        subtitle={`Current branch: ${branchData?.current_branch || 'HEAD'} (${localBranches.length} local)`}
      >
        {loading ? (
          <div className="ds-projects__state">Loading branches...</div>
        ) : (
          <BranchList
            branches={branchData?.branches || []}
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
          <label className="ds-checkbox">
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
