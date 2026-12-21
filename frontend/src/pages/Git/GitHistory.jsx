import { Search } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { CommitList } from '../../components/git/CommitList';
import { DiffViewer } from '../../components/git/DiffViewer';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchCommitDetail,
  fetchCommits,
  fetchRepositoryOverview,
} from '../../services/gitService';
import './GitHistory.css';

export function GitHistoryPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [commits, setCommits] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [search, setSearch] = useState('');
  const [selectedCommit, setSelectedCommit] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const loadCommits = useCallback(
    async (offset = 0, append = false, query = search) => {
      try {
        const res = await fetchCommits(repositoryId, { search: query, limit: 30, offset });
        setCommits((prev) => (append ? [...prev, ...res.commits] : res.commits));
        setHasMore(res.has_more);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to load commit history.');
      }
    },
    [repositoryId, search]
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchRepositoryOverview(repositoryId),
      fetchCommits(repositoryId, { limit: 30, offset: 0 }),
    ])
      .then(([ov, commitRes]) => {
        if (!active) return;
        setRepository(ov.repository);
        setCommits(commitRes.commits || []);
        setHasMore(Boolean(commitRes.has_more));
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load commit history.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [repositoryId]);

  const handleSearch = async (e) => {
    e.preventDefault();
    setLoading(true);
    await loadCommits(0, false, search);
    setLoading(false);
  };

  const handleSelectCommit = async (commit) => {
    setDetailLoading(true);
    try {
      const detail = await fetchCommitDetail(repositoryId, commit.hash);
      setSelectedCommit(detail);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to load commit details.');
    } finally {
      setDetailLoading(false);
    }
  };

  const handleCopyHash = async (hash) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(hash);
        setNotice(`Copied commit hash: ${hash}`);
      }
    } catch {
      setNotice(`Commit hash: ${hash}`);
    }
  };

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={() => loadCommits(0, false, search)}
      />

      <form className="ds-projects__toolbar" onSubmit={handleSearch}>
        <div className="ds-projects__search-wrap">
          <Search size={14} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            placeholder="Search commit messages..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search commit messages"
          />
        </div>
        <Button type="submit" variant="secondary" size="md">
          Search
        </Button>
      </form>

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

      {loading ? (
        <Card title="Commit History">
          <div className="ds-projects__state">Loading commit history...</div>
        </Card>
      ) : (
        <div className="ds-history-layout">
          <Card title="Commits" subtitle={`${commits.length} loaded`}>
            <CommitList
              commits={commits}
              selectedHash={selectedCommit?.commit?.hash}
              onSelectCommit={handleSelectCommit}
              onCopyHash={handleCopyHash}
            />
            {hasMore && (
              <div className="ds-history-more">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => loadCommits(commits.length, true, search)}
                >
                  Load More Commits
                </Button>
              </div>
            )}
          </Card>

          <Card
            title="Commit Inspector"
            subtitle={
              selectedCommit
                ? `${selectedCommit.commit.short_hash} · ${selectedCommit.commit.author}`
                : 'Select a commit to inspect changed files and diff'
            }
          >
            {detailLoading ? (
              <div className="ds-projects__state">Loading commit diff...</div>
            ) : !selectedCommit ? (
              <div className="ds-projects__state">
                Click a commit on the left to view changed files and patch details.
              </div>
            ) : (
              <div className="ds-detail-stack">
                <div>
                  <div className="ds-section-heading">
                    Changed Files ({selectedCommit.files.length})
                  </div>
                  <div className="ds-project-card__badges">
                    {selectedCommit.files.map((f) => (
                      <Badge key={`${f.status}-${f.path}`} variant="muted">
                        <span className="mono">
                          {f.status} {f.path}
                        </span>
                      </Badge>
                    ))}
                  </div>
                </div>
                <DiffViewer diff={selectedCommit.diff} />
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
