import { GitCompare, Search } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { CommitList } from '../../components/git/CommitList';
import { DiffViewer } from '../../components/git/DiffViewer';
import { GitNavTabs } from '../../components/git/GitNavTabs';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  compareCommits,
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
  const [authorFilter, setAuthorFilter] = useState('');
  const [sinceFilter, setSinceFilter] = useState('');
  const [selectedCommit, setSelectedCommit] = useState(null);
  const [compareBase, setCompareBase] = useState('');
  const [compareTarget, setCompareTarget] = useState('');
  const [comparison, setComparison] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const loadCommits = useCallback(
    async (offset = 0, append = false, query = search, author = authorFilter, since = sinceFilter) => {
      try {
        const res = await fetchCommits(repositoryId, {
          search: query,
          author,
          since,
          limit: 30,
          offset,
        });
        setCommits((prev) => (append ? [...prev, ...res.commits] : res.commits));
        setHasMore(res.has_more);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to load commit history.');
      }
    },
    [repositoryId, search, authorFilter, sinceFilter]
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
    await loadCommits(0, false, search, authorFilter, sinceFilter);
    setLoading(false);
  };

  const handleCompare = async (e) => {
    e.preventDefault();
    if (!compareBase.trim() || !compareTarget.trim()) return;
    setDetailLoading(true);
    setNotice(null);
    try {
      const cmp = await compareCommits(repositoryId, compareBase.trim(), compareTarget.trim());
      setComparison(cmp);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to compare commits.');
    } finally {
      setDetailLoading(false);
    }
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
        <input
          type="text"
          className="ds-input"
          placeholder="Filter by author..."
          value={authorFilter}
          onChange={(e) => setAuthorFilter(e.target.value)}
          aria-label="Filter by author"
          style={{ maxWidth: 180 }}
        />
        <input
          type="text"
          className="ds-input"
          placeholder="Since (e.g. 2026-01-01)"
          value={sinceFilter}
          onChange={(e) => setSinceFilter(e.target.value)}
          aria-label="Filter since date"
          style={{ maxWidth: 170 }}
        />
        <Button type="submit" variant="secondary" size="md">
          Search
        </Button>
      </form>

      {commits.length >= 2 && (
        <form className="ds-projects__toolbar" onSubmit={handleCompare}>
          <select
            className="ds-input mono"
            aria-label="Compare base commit"
            value={compareBase}
            onChange={(e) => setCompareBase(e.target.value)}
          >
            <option value="">Compare base commit...</option>
            {commits.map((c) => (
              <option key={`base-${c.hash}`} value={c.hash}>
                {c.short_hash} — {c.message.slice(0, 48)}
              </option>
            ))}
          </select>
          <select
            className="ds-input mono"
            aria-label="Compare target commit"
            value={compareTarget}
            onChange={(e) => setCompareTarget(e.target.value)}
          >
            <option value="">Compare target commit...</option>
            {commits.map((c) => (
              <option key={`target-${c.hash}`} value={c.hash}>
                {c.short_hash} — {c.message.slice(0, 48)}
              </option>
            ))}
          </select>
          <Button type="submit" variant="secondary" size="sm" disabled={!compareBase || !compareTarget}>
            <GitCompare size={13} /> Compare Commits
          </Button>
        </form>
      )}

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
            {comparison ? (
              <div className="ds-detail-stack">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>Comparing {comparison.base.slice(0, 8)}..{comparison.target.slice(0, 8)}</strong>
                  <Button variant="ghost" size="sm" onClick={() => setComparison(null)}>
                    Close Compare
                  </Button>
                </div>
                {comparison.diff_stat && <pre className="ds-browser__code mono">{comparison.diff_stat}</pre>}
                <DiffViewer diff={comparison.diff} />
              </div>
            ) : detailLoading ? (
              <div className="ds-projects__state">Loading commit diff...</div>
            ) : !selectedCommit ? (
              <div className="ds-projects__state">
                Click a commit on the left to view changed files and patch details.
              </div>
            ) : (
              <div className="ds-detail-stack">
                {(selectedCommit.commit.parents || []).length > 0 && (
                  <div className="ds-muted-text mono">
                    Parents: {selectedCommit.commit.parents.map((p) => p.slice(0, 8)).join(', ')}
                  </div>
                )}
                <div>
                  <div className="ds-section-heading">
                    Changed Files ({selectedCommit.commit.changed_files_count ?? selectedCommit.files.length})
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
