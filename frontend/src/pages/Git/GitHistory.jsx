import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  GitCommitHorizontal,
  GitCompare,
  RotateCcw,
  Search,
  User,
  X,
} from 'lucide-react';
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

function getFileStatusClass(status) {
  const code = String(status || '').trim().toUpperCase().charAt(0);
  if (code === 'A') return 'is-a';
  if (code === 'M') return 'is-m';
  if (code === 'D') return 'is-d';
  if (code === 'R' || code === 'C') return 'is-r';
  return 'is-other';
}

export function GitHistoryPage() {
  const { repositoryId } = useParams();

  const [repository, setRepository] = useState(null);
  const [commits, setCommits] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [search, setSearch] = useState('');
  const [authorFilter, setAuthorFilter] = useState('');
  const [sinceFilter, setSinceFilter] = useState('');
  const [selectedCommit, setSelectedCommit] = useState(null);
  const [showCompareBar, setShowCompareBar] = useState(false);
  const [compareBase, setCompareBase] = useState('');
  const [compareTarget, setCompareTarget] = useState('');
  const [comparison, setComparison] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [noticeTone, setNoticeTone] = useState('info');

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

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

  const handleClearFilters = async () => {
    setSearch('');
    setAuthorFilter('');
    setSinceFilter('');
    setLoading(true);
    await loadCommits(0, false, '', '', '');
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
      pushNotice(err instanceof Error ? err.message : 'Unable to compare commits.', 'error');
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSelectCommit = async (commit) => {
    setComparison(null);
    setDetailLoading(true);
    try {
      const detail = await fetchCommitDetail(repositoryId, commit.hash);
      setSelectedCommit(detail);
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to load commit details.', 'error');
    } finally {
      setDetailLoading(false);
    }
  };

  const handleCopyHash = async (hash) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(hash);
        pushNotice(`Copied commit hash: ${hash}`, 'success');
      }
    } catch {
      pushNotice(`Commit hash: ${hash}`, 'info');
    }
  };

  const hasFilters = Boolean(search.trim() || authorFilter.trim() || sinceFilter.trim());

  return (
    <div className="ds-git-page">
      <GitNavTabs
        repositoryId={repositoryId}
        repository={repository}
        onAfterSync={() => loadCommits(0, false, search)}
      />

      <div className="ds-history-toolbar">
        <form className="ds-history-toolbar__row" onSubmit={handleSearch}>
          <div className="ds-history-search-wrap">
            <Search size={14} className="ds-history-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-history-search-input"
              placeholder="Search commit messages..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search commit messages"
            />
            {search && (
              <button
                type="button"
                className="ds-history-search-clear"
                onClick={() => setSearch('')}
                aria-label="Clear message search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="ds-history-filter-wrap">
            <User size={13} className="ds-history-filter-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-history-filter-input"
              placeholder="Author..."
              value={authorFilter}
              onChange={(e) => setAuthorFilter(e.target.value)}
              aria-label="Filter by author"
            />
          </div>

          <div className="ds-history-filter-wrap">
            <Calendar size={13} className="ds-history-filter-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-history-filter-input"
              placeholder="Since (YYYY-MM-DD)"
              value={sinceFilter}
              onChange={(e) => setSinceFilter(e.target.value)}
              aria-label="Filter since date"
            />
          </div>

          <Button type="submit" variant="primary" size="sm">
            Search
          </Button>

          {hasFilters && (
            <Button type="button" variant="ghost" size="sm" onClick={handleClearFilters}>
              <RotateCcw size={12} />
              <span>Clear</span>
            </Button>
          )}

          {commits.length >= 2 && (
            <Button
              type="button"
              variant={showCompareBar || comparison ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => setShowCompareBar((prev) => !prev)}
            >
              <GitCompare size={13} />
              <span>Compare</span>
            </Button>
          )}
        </form>

        {showCompareBar && commits.length >= 2 && (
          <form className="ds-history-toolbar__compare" onSubmit={handleCompare}>
            <select
              className="ds-input mono ds-history-compare-select"
              aria-label="Compare base commit"
              value={compareBase}
              onChange={(e) => setCompareBase(e.target.value)}
            >
              <option value="">Base commit...</option>
              {commits.map((c) => (
                <option key={`base-${c.hash}`} value={c.hash}>
                  {c.short_hash} — {c.message.slice(0, 48)}
                </option>
              ))}
            </select>
            <ArrowRight size={14} className="ds-history-compare-arrow" aria-hidden="true" />
            <select
              className="ds-input mono ds-history-compare-select"
              aria-label="Compare target commit"
              value={compareTarget}
              onChange={(e) => setCompareTarget(e.target.value)}
            >
              <option value="">Target commit...</option>
              {commits.map((c) => (
                <option key={`target-${c.hash}`} value={c.hash}>
                  {c.short_hash} — {c.message.slice(0, 48)}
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
              <span>Run Compare</span>
            </Button>
          </form>
        )}
      </div>

      {notice && (
        <div
          className={`ds-history-banner is-${noticeTone}`}
          role={noticeTone === 'error' ? 'alert' : 'status'}
        >
          <span className="ds-history-banner__main mono">
            {noticeTone === 'error' ? (
              <AlertTriangle size={15} />
            ) : noticeTone === 'success' ? (
              <CheckCircle2 size={15} />
            ) : (
              <GitCommitHorizontal size={15} />
            )}
            <span>{notice}</span>
          </span>
          <button
            type="button"
            className="ds-history-banner__close"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {error && (
        <div className="ds-history-banner is-error" role="alert">
          <span className="ds-history-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
        </div>
      )}

      {loading ? (
        <div className="ds-history-skeleton-grid" aria-label="Loading commit history">
          <div className="ds-history-skeleton-block" />
          <div className="ds-history-skeleton-block" />
        </div>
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

          <div className="ds-history-inspector">
            <Card
              title="Commit Inspector"
              subtitle={
                comparison
                  ? `Comparing ${comparison.base.slice(0, 8)}..${comparison.target.slice(0, 8)}`
                  : selectedCommit
                    ? `${selectedCommit.commit.short_hash} · ${selectedCommit.commit.author}`
                    : 'Select a commit to inspect changed files and diff'
              }
            >
              {comparison ? (
                <div className="ds-detail-stack">
                  <div className="ds-history-compare-head">
                    <span className="ds-history-compare-label mono">
                      <Badge variant="muted">{comparison.base.slice(0, 8)}</Badge>
                      <ArrowRight size={13} className="ds-history-compare-arrow" />
                      <Badge variant="active">{comparison.target.slice(0, 8)}</Badge>
                    </span>
                    <Button variant="ghost" size="sm" onClick={() => setComparison(null)}>
                      <X size={13} />
                      <span>Close Compare</span>
                    </Button>
                  </div>
                  {comparison.diff_stat && (
                    <pre className="ds-history-code-scroll mono">{comparison.diff_stat}</pre>
                  )}
                  <DiffViewer diff={comparison.diff} />
                </div>
              ) : detailLoading ? (
                <div className="ds-history-empty">Loading commit diff...</div>
              ) : !selectedCommit ? (
                <div className="ds-history-empty">
                  <GitCommitHorizontal size={22} aria-hidden="true" />
                  <span>Click a commit on the left to view changed files and patch details.</span>
                </div>
              ) : (
                <div className="ds-detail-stack">
                  {(selectedCommit.commit.parents || []).length > 0 && (
                    <div className="ds-history-parents">
                      <span>Parents:</span>
                      {selectedCommit.commit.parents.map((p) => (
                        <Badge key={p} variant="muted">
                          <span className="mono">{p.slice(0, 8)}</span>
                        </Badge>
                      ))}
                    </div>
                  )}
                  <div>
                    <div className="ds-section-heading">
                      Changed Files (
                      {selectedCommit.commit.changed_files_count ?? selectedCommit.files.length})
                    </div>
                    <div className="ds-history-files-wrap">
                      {selectedCommit.files.map((f) => (
                        <span key={`${f.status}-${f.path}`} className="ds-history-file-chip mono">
                          <span
                            className={`ds-history-file-status ${getFileStatusClass(f.status)}`}
                          >
                            {f.status}
                          </span>
                          <span className="ds-history-file-path" title={f.path}>
                            {f.path}
                          </span>
                        </span>
                      ))}
                    </div>
                  </div>
                  <DiffViewer diff={selectedCommit.diff} />
                </div>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
