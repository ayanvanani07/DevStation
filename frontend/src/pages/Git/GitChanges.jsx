import { Check, Minus, Plus } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { ChangesList } from '../../components/git/ChangesList';
import { DiffViewer } from '../../components/git/DiffViewer';
import { GitConflictPanel } from '../../components/git/GitConflictPanel';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createCommit,
  discardFiles,
  fetchRepositoryChanges,
  fetchRepositoryDiff,
  fetchRepositoryOverview,
  stageFiles,
  unstageFiles,
} from '../../services/gitService';
import './GitChanges.css';

export function GitChangesPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [status, setStatus] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedStaged, setSelectedStaged] = useState(false);
  const [diff, setDiff] = useState(null);
  const [diffLoading, setDiffLoading] = useState(false);

  const [commitMessage, setCommitMessage] = useState('');
  const [commitDescription, setCommitDescription] = useState('');
  const [amend, setAmend] = useState(false);
  const [committing, setCommitting] = useState(false);

  const [discardTarget, setDiscardTarget] = useState(null);
  const [discardBusy, setDiscardBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const reloadChanges = useCallback(async () => {
    setError(null);
    try {
      const [ov, ch] = await Promise.all([
        fetchRepositoryOverview(repositoryId),
        fetchRepositoryChanges(repositoryId),
      ]);
      setRepository(ov.repository);
      setStatus(ch);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load working tree changes.');
    } finally {
      setLoading(false);
    }
  }, [repositoryId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchRepositoryOverview(repositoryId),
      fetchRepositoryChanges(repositoryId),
    ])
      .then(([ov, ch]) => {
        if (!active) return;
        setRepository(ov.repository);
        setStatus(ch);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load working tree changes.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleSelectFile = async (item, staged) => {
    setSelectedFile(item.path);
    setSelectedStaged(staged);
    setDiffLoading(true);
    try {
      const res = await fetchRepositoryDiff(repositoryId, { path: item.path, staged });
      setDiff(res);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to load file diff.');
    } finally {
      setDiffLoading(false);
    }
  };

  const handleStage = async (paths, all = false) => {
    setNotice(null);
    try {
      const next = await stageFiles(repositoryId, { paths, all });
      setStatus(next);
      if (selectedFile) {
        const res = await fetchRepositoryDiff(repositoryId, {
          path: selectedFile,
          staged: selectedStaged,
        });
        setDiff(res);
      }
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to stage file(s).');
    }
  };

  const handleUnstage = async (paths, all = false) => {
    setNotice(null);
    try {
      const next = await unstageFiles(repositoryId, { paths, all });
      setStatus(next);
      if (selectedFile) {
        const res = await fetchRepositoryDiff(repositoryId, {
          path: selectedFile,
          staged: selectedStaged,
        });
        setDiff(res);
      }
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to unstage file(s).');
    }
  };

  const handleConfirmDiscard = async () => {
    if (!discardTarget) return;
    setDiscardBusy(true);
    try {
      const next = await discardFiles(repositoryId, {
        paths: [discardTarget.path],
        includeUntracked: discardTarget.is_untracked,
        confirmed: true,
      });
      setStatus(next);
      if (selectedFile === discardTarget.path) {
        setSelectedFile(null);
        setDiff(null);
      }
      setNotice(`Discarded changes for ${discardTarget.path}.`);
      setDiscardTarget(null);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to discard changes.');
    } finally {
      setDiscardBusy(false);
    }
  };

  const handleCommit = async (e) => {
    e.preventDefault();
    if (!commitMessage.trim()) {
      setNotice('Commit message cannot be empty.');
      return;
    }
    setCommitting(true);
    setNotice(null);
    try {
      const created = await createCommit(repositoryId, {
        message: commitMessage.trim(),
        description: commitDescription.trim(),
        amend,
        confirmAmend: amend,
      });
      setCommitMessage('');
      setCommitDescription('');
      setAmend(false);
      setSelectedFile(null);
      setDiff(null);
      setNotice(`Committed ${created.short_hash}: ${created.message}`);
      await reloadChanges();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Commit failed.');
    } finally {
      setCommitting(false);
    }
  };

  const stagedCount = status?.staged_count || 0;

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadChanges}
      />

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

      <GitConflictPanel status={status} projectId={repository?.project_id} />

      {loading ? (
        <Card title="Working Tree Changes">
          <div className="ds-projects__state">Inspecting working tree changes...</div>
        </Card>
      ) : (
        <div className="ds-changes-layout">
          <div className="ds-changes-sidebar">
            <Card
              title="Changed Files"
              subtitle={`Staged: ${stagedCount} · Unstaged: ${status?.unstaged_count || 0} · Untracked: ${status?.untracked_count || 0}`}
              action={
                <div className="ds-table__actions">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleStage([], true)}
                    disabled={!status?.is_dirty}
                  >
                    <Plus size={12} />
                    <span>Stage All</span>
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleUnstage([], true)}
                    disabled={stagedCount === 0}
                  >
                    <Minus size={12} />
                    <span>Unstage All</span>
                  </Button>
                </div>
              }
            >
              <ChangesList
                changes={status?.changes || []}
                selectedFile={selectedFile}
                selectedStaged={selectedStaged}
                onSelectFile={handleSelectFile}
                onStageFile={(path) => handleStage([path], false)}
                onUnstageFile={(path) => handleUnstage([path], false)}
                onDiscardFile={(item) => setDiscardTarget(item)}
              />
            </Card>

            <Card title="Create Commit" subtitle="Commits only staged changes">
              <form className="ds-form" onSubmit={handleCommit}>
                <div className="ds-form__field">
                  <label htmlFor="commit-msg">Commit Message</label>
                  <textarea
                    id="commit-msg"
                    className="ds-input ds-textarea"
                    rows={2}
                    value={commitMessage}
                    onChange={(e) => setCommitMessage(e.target.value)}
                    placeholder="Commit summary..."
                    required
                  />
                </div>

                <div className="ds-form__field">
                  <label htmlFor="commit-desc">Description (optional)</label>
                  <textarea
                    id="commit-desc"
                    className="ds-input ds-textarea"
                    rows={2}
                    value={commitDescription}
                    onChange={(e) => setCommitDescription(e.target.value)}
                    placeholder="Extended context for commit body..."
                  />
                </div>

                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={amend}
                    onChange={(e) => setAmend(e.target.checked)}
                  />
                  <span>Amend previous commit (rewrites local history)</span>
                </label>

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  disabled={committing || !commitMessage.trim() || (stagedCount === 0 && !amend)}
                >
                  <Check size={14} />
                  <span>{committing ? 'Committing...' : 'Commit Staged Changes'}</span>
                </Button>
              </form>
            </Card>
          </div>

          <Card
            title="Unified Diff"
            subtitle={
              selectedFile
                ? `${selectedFile} (${selectedStaged ? 'staged' : 'working tree'})`
                : 'Select a changed file'
            }
          >
            <DiffViewer diff={diff} loading={diffLoading} />
          </Card>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(discardTarget)}
        title="Discard Working Tree Changes"
        message={
          discardTarget
            ? `Discard local changes to '${discardTarget.path}'?`
            : 'Discard changes?'
        }
        detail={
          discardTarget?.is_untracked
            ? 'This untracked file will be permanently deleted from disk.'
            : 'Uncommitted modifications in the working tree will be reverted to HEAD and cannot be undone.'
        }
        confirmLabel="Discard Changes"
        busy={discardBusy}
        onConfirm={handleConfirmDiscard}
        onCancel={() => setDiscardTarget(null)}
      />
    </div>
  );
}
