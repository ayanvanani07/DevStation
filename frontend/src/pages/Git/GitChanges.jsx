import {
  AlertTriangle,
  Check,
  CheckCircle2,
  FileDiff,
  Minus,
  Plus,
  X,
} from 'lucide-react';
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
  const [noticeTone, setNoticeTone] = useState('info');

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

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
      pushNotice(err instanceof Error ? err.message : 'Unable to load file diff.', 'error');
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
      pushNotice(err instanceof Error ? err.message : 'Unable to stage file(s).', 'error');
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
      pushNotice(err instanceof Error ? err.message : 'Unable to unstage file(s).', 'error');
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
      pushNotice(`Discarded changes for ${discardTarget.path}.`, 'success');
      setDiscardTarget(null);
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to discard changes.', 'error');
    } finally {
      setDiscardBusy(false);
    }
  };

  const handleCommit = async (e) => {
    e.preventDefault();
    if (!commitMessage.trim()) {
      pushNotice('Commit message cannot be empty.', 'error');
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
      pushNotice(`Committed ${created.short_hash}: ${created.message}`, 'success');
      await reloadChanges();
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Commit failed.', 'error');
    } finally {
      setCommitting(false);
    }
  };

  const stagedCount = status?.staged_count || 0;
  const unstagedCount = status?.unstaged_count || 0;
  const untrackedCount = status?.untracked_count || 0;
  const totalChanges = stagedCount + unstagedCount + untrackedCount;
  const msgLength = commitMessage.length;
  const commitDisabled = committing || !commitMessage.trim() || (stagedCount === 0 && !amend);

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={reloadChanges}
      />

      {!loading && status && (
        <div className="ds-changes-summary">
          {totalChanges === 0 ? (
            <span className="ds-changes-pill is-clean">
              <span className="ds-changes-pill__dot" aria-hidden="true" />
              Working Tree Clean
            </span>
          ) : (
            <>
              <span className="ds-changes-pill is-staged">
                <span className="ds-changes-pill__dot" aria-hidden="true" />
                <strong>{stagedCount}</strong> Staged
              </span>
              <span className="ds-changes-pill is-unstaged">
                <span className="ds-changes-pill__dot" aria-hidden="true" />
                <strong>{unstagedCount}</strong> Unstaged
              </span>
              <span className="ds-changes-pill is-untracked">
                <span className="ds-changes-pill__dot" aria-hidden="true" />
                <strong>{untrackedCount}</strong> Untracked
              </span>
            </>
          )}
        </div>
      )}

      {notice && (
        <div
          className={`ds-changes-banner is-${noticeTone}`}
          role={noticeTone === 'error' ? 'alert' : 'status'}
        >
          <span className="ds-changes-banner__main">
            {noticeTone === 'error' ? (
              <AlertTriangle size={15} />
            ) : noticeTone === 'success' ? (
              <CheckCircle2 size={15} />
            ) : (
              <FileDiff size={15} />
            )}
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-changes-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {error && (
        <div className="ds-changes-banner is-error" role="alert">
          <span className="ds-changes-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
        </div>
      )}

      <GitConflictPanel status={status} projectId={repository?.project_id} />

      {loading ? (
        <div className="ds-changes-skeleton-grid" aria-label="Inspecting working tree changes">
          <div className="ds-changes-skeleton-block" />
          <div className="ds-changes-skeleton-block" />
        </div>
      ) : (
        <div className="ds-changes-layout">
          <div className="ds-changes-sidebar">
            <Card
              title="Changed Files"
              subtitle={`Staged: ${stagedCount} · Unstaged: ${unstagedCount} · Untracked: ${untrackedCount}`}
              action={
                <div className="ds-changes-header-actions">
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
                  <div className="ds-changes-label-row">
                    <label htmlFor="commit-msg">Commit Message</label>
                    <span
                      className={`ds-changes-char-count ${msgLength > 72 ? 'is-long' : ''}`}
                      title="Recommended summary length is 72 characters or fewer"
                    >
                      {msgLength}/72
                    </span>
                  </div>
                  <textarea
                    id="commit-msg"
                    className="ds-input ds-textarea"
                    rows={2}
                    value={commitMessage}
                    onChange={(e) => setCommitMessage(e.target.value)}
                    placeholder="Summarize your staged changes..."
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

                <label className={`ds-changes-amend-box ${amend ? 'is-checked' : ''}`}>
                  <input
                    type="checkbox"
                    checked={amend}
                    onChange={(e) => setAmend(e.target.checked)}
                  />
                  <span>
                    Amend previous commit{' '}
                    {amend && <strong>(rewrites local commit history)</strong>}
                  </span>
                </label>

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  disabled={commitDisabled}
                >
                  <Check size={14} />
                  <span>{committing ? 'Committing...' : 'Commit Staged Changes'}</span>
                </Button>

                {stagedCount === 0 && !amend && (
                  <span className="ds-changes-commit-hint">
                    Stage at least one file or enable Amend to create a commit.
                  </span>
                )}
              </form>
            </Card>
          </div>

          <div className="ds-changes-diff-card">
            <Card
              title="Unified Diff"
              subtitle={selectedFile || 'Select a changed file from the list'}
              action={
                selectedFile ? (
                  <span
                    className={`ds-changes-scope-pill ${
                      selectedStaged ? 'is-staged' : 'is-working'
                    }`}
                  >
                    {selectedStaged ? 'Staged' : 'Working Tree'}
                  </span>
                ) : null
              }
            >
              <DiffViewer diff={diff} loading={diffLoading} />
            </Card>
          </div>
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
