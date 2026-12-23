import {
  AlertTriangle,
  CheckCircle2,
  FolderGit2,
  FolderSearch,
  GitBranch,
  Link2,
  Plus,
  RotateCcw,
  ScanSearch,
  Search,
  Terminal,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Modal } from '../../components/common/Modal';
import { RepositoryCard } from '../../components/git/RepositoryCard';
import { Button } from '../../components/ui/Button';
import {
  discoverRepositories,
  fetchRepositories,
  openRepositoryFolder,
  refreshRepository,
  registerRepository,
} from '../../services/gitService';
import { fetchProjects } from '../../services/projectService';
import './GitOverview.css';

function RegisterRepoForm({ projects, onClose, onRegister }) {
  const [path, setPath] = useState('');
  const [name, setName] = useState('');
  const [projectId, setProjectId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleBrowse = async () => {
    if (!window.devstationDesktop?.selectDirectory) return;
    const res = await window.devstationDesktop.selectDirectory();
    if (!res.canceled && res.path) {
      setPath(res.path);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!path.trim()) {
      setError('Repository path is required.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onRegister({
        path: path.trim(),
        repository_name: name.trim() || null,
        project_id: projectId ? Number(projectId) : null,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to register repository.');
    } finally {
      setSubmitting(false);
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
        <label htmlFor="git-repo-path">Repository Directory</label>
        <div className="ds-form__path-row">
          <input
            id="git-repo-path"
            type="text"
            className="ds-input mono"
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="D:\DevStation"
            required
          />
          {typeof window !== 'undefined' && window.devstationDesktop?.selectDirectory && (
            <Button variant="secondary" size="md" onClick={handleBrowse}>
              <FolderSearch size={14} />
              <span>Browse</span>
            </Button>
          )}
        </div>
      </div>

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="git-repo-name">Display Name (optional)</label>
          <input
            id="git-repo-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Defaults to folder name"
          />
        </div>

        <div className="ds-form__field">
          <label htmlFor="git-repo-project">Linked Project (optional)</label>
          <select
            id="git-repo-project"
            className="ds-input"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            <option value="">Auto-detect or none</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={submitting}>
          {submitting ? 'Registering...' : 'Register Repository'}
        </Button>
      </div>
    </form>
  );
}

export function GitOverviewPage() {
  const [repositories, setRepositories] = useState([]);
  const [gitCli, setGitCli] = useState({ available: true, version: null });
  const [projects, setProjects] = useState([]);
  const [search, setSearch] = useState('');
  const [scopeFilter, setScopeFilter] = useState('all'); // all | linked | standalone
  const [loading, setLoading] = useState(true);
  const [discovering, setDiscovering] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [noticeTone, setNoticeTone] = useState('info'); // info | success | error
  const [modalOpen, setModalOpen] = useState(false);

  const pushNotice = (message, tone = 'info') => {
    setNotice(message);
    setNoticeTone(tone);
  };

  const reloadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [repoData, projList] = await Promise.all([fetchRepositories(), fetchProjects()]);
      setRepositories(repoData.repositories || []);
      setGitCli(repoData.git_cli || { available: false });
      setProjects(projList || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load Git repositories.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchRepositories(), fetchProjects()])
      .then(([repoData, projList]) => {
        if (!active) return;
        setRepositories(repoData.repositories || []);
        setGitCli(repoData.git_cli || { available: false });
        setProjects(projList || []);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load Git repositories.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const stats = useMemo(() => {
    const total = repositories.length;
    const linked = repositories.filter((r) => Boolean(r.project_id || r.project_name)).length;
    const branches = new Set(
      repositories.map((r) => r.current_branch).filter(Boolean)
    ).size;
    const hasDirtyField = repositories.some(
      (r) => typeof r.is_dirty === 'boolean' || typeof r.changed_files_count === 'number'
    );
    const dirtyCount = repositories.filter(
      (r) => r.is_dirty === true || Number(r.changed_files_count) > 0
    ).length;
    return { total, linked, branches, hasDirtyField, dirtyCount };
  }, [repositories]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return repositories.filter((r) => {
      const isLinked = Boolean(r.project_id || r.project_name);
      if (scopeFilter === 'linked' && !isLinked) return false;
      if (scopeFilter === 'standalone' && isLinked) return false;
      if (!q) return true;
      return `${r.repository_name} ${r.repository_path} ${r.current_branch || ''} ${r.project_name || ''}`
        .toLowerCase()
        .includes(q);
    });
  }, [repositories, search, scopeFilter]);

  const hasFilters = Boolean(search.trim() || scopeFilter !== 'all');

  const handleDiscover = async () => {
    setDiscovering(true);
    setNotice(null);
    try {
      const res = await discoverRepositories();
      setRepositories(res.repositories || []);
      pushNotice(
        `Scanned registered projects: ${res.discovered_count} Git repository(s) found, ${res.registered_count} newly registered.`,
        res.registered_count > 0 ? 'success' : 'info'
      );
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Repository discovery failed.', 'error');
    } finally {
      setDiscovering(false);
    }
  };

  const handleRegister = async (payload) => {
    await registerRepository(payload);
    await reloadData();
    pushNotice('Repository registered successfully.', 'success');
  };

  const handleOpenFolder = async (repo) => {
    try {
      const res = await openRepositoryFolder(repo.id);
      pushNotice(res.message, 'info');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to open repository folder.', 'error');
    }
  };

  const handleRefresh = async (repo) => {
    try {
      await refreshRepository(repo.id);
      await reloadData();
      pushNotice(`Refreshed '${repo.repository_name}'.`, 'success');
    } catch (err) {
      pushNotice(err instanceof Error ? err.message : 'Unable to refresh repository.', 'error');
    }
  };

  return (
    <div className="ds-git-overview">
      {!loading && (
        <div className="ds-git-kpi-strip">
          <div className="ds-git-kpi is-info">
            <div className="ds-git-kpi__body">
              <span className="ds-git-kpi__label">Repositories</span>
              <span className="ds-git-kpi__value">{stats.total}</span>
              <span className="ds-git-kpi__sub">Registered local repos</span>
            </div>
            <span className="ds-git-kpi__icon" aria-hidden="true">
              <FolderGit2 size={17} />
            </span>
          </div>

          <div className="ds-git-kpi">
            <div className="ds-git-kpi__body">
              <span className="ds-git-kpi__label">Project Linked</span>
              <span className="ds-git-kpi__value">{stats.linked}</span>
              <span className="ds-git-kpi__sub">
                {stats.total - stats.linked} standalone
              </span>
            </div>
            <span className="ds-git-kpi__icon" aria-hidden="true">
              <Link2 size={17} />
            </span>
          </div>

          <div
            className={`ds-git-kpi ${
              stats.hasDirtyField && stats.dirtyCount > 0 ? 'is-warn' : ''
            }`}
          >
            <div className="ds-git-kpi__body">
              <span className="ds-git-kpi__label">
                {stats.hasDirtyField ? 'Pending Changes' : 'Active Branches'}
              </span>
              <span className="ds-git-kpi__value">
                {stats.hasDirtyField ? stats.dirtyCount : stats.branches}
              </span>
              <span className="ds-git-kpi__sub">
                {stats.hasDirtyField
                  ? `${stats.total - stats.dirtyCount} clean repos`
                  : 'Distinct current branches'}
              </span>
            </div>
            <span className="ds-git-kpi__icon" aria-hidden="true">
              <GitBranch size={17} />
            </span>
          </div>

          <div className={`ds-git-kpi ${gitCli.available ? 'is-ok' : 'is-err'}`}>
            <div className="ds-git-kpi__body">
              <span className="ds-git-kpi__label">Git CLI</span>
              <span className="ds-git-kpi__value">
                {gitCli.available ? (gitCli.version ? `v${gitCli.version}` : 'Ready') : 'Missing'}
              </span>
              <span className="ds-git-kpi__sub">
                {gitCli.available ? 'Available on PATH' : 'Install Git for Windows'}
              </span>
            </div>
            <span className="ds-git-kpi__icon" aria-hidden="true">
              <Terminal size={17} />
            </span>
          </div>
        </div>
      )}

      <div className="ds-git-toolbar">
        <div className="ds-git-toolbar__main">
          <div className="ds-git-search-wrap">
            <Search size={14} className="ds-git-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-git-search-input"
              placeholder="Search repositories by name, path, or branch..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search repositories"
            />
            {search && (
              <button
                type="button"
                className="ds-git-search-clear"
                onClick={() => setSearch('')}
                aria-label="Clear search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="ds-git-toolbar__actions">
            <Button
              variant="secondary"
              size="md"
              onClick={handleDiscover}
              disabled={discovering || !gitCli.available}
            >
              <ScanSearch size={14} className={discovering ? 'ds-spin' : ''} />
              <span>{discovering ? 'Discovering...' : 'Discover in Projects'}</span>
            </Button>
            <Button
              variant="primary"
              size="md"
              onClick={() => setModalOpen(true)}
              disabled={!gitCli.available}
            >
              <Plus size={14} />
              <span>Register Repository</span>
            </Button>
          </div>
        </div>

        <div className="ds-git-toolbar__sub">
          <div className="ds-git-toolbar__actions">
            <div className="ds-git-segmented" role="group" aria-label="Filter repositories">
              {[
                { id: 'all', label: 'All' },
                { id: 'linked', label: 'Project Linked' },
                { id: 'standalone', label: 'Standalone' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`ds-git-seg-btn ${scopeFilter === opt.id ? 'is-active' : ''}`}
                  onClick={() => setScopeFilter(opt.id)}
                  aria-pressed={scopeFilter === opt.id}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setSearch('');
                  setScopeFilter('all');
                }}
              >
                <RotateCcw size={12} />
                <span>Clear</span>
              </Button>
            )}
          </div>

          {!loading && (
            <span className="ds-git-count">
              {filtered.length === repositories.length
                ? `${repositories.length} repo${repositories.length === 1 ? '' : 's'}`
                : `${filtered.length} of ${repositories.length} shown`}
            </span>
          )}
        </div>
      </div>

      {!loading && !gitCli.available && (
        <div className="ds-git-alert-box" role="alert">
          <AlertTriangle size={18} className="ds-git-alert-box__icon" aria-hidden="true" />
          <div>
            <h2 className="ds-git-alert-box__title">Git CLI Unavailable</h2>
            <p className="ds-git-alert-box__msg">
              Git was not detected on PATH. Install Git for Windows and check the Environment
              Manager before using Git operations.
            </p>
          </div>
        </div>
      )}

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
              <FolderGit2 size={15} />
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
          <Button variant="secondary" size="sm" onClick={reloadData}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <div className="ds-git-skeleton-grid" aria-label="Loading registered repositories">
          <div className="ds-git-skeleton-card" />
          <div className="ds-git-skeleton-card" />
          <div className="ds-git-skeleton-card" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="ds-git-empty">
          <span className="ds-git-empty__icon" aria-hidden="true">
            <FolderGit2 size={20} />
          </span>
          <h3>
            {repositories.length === 0 ? 'No Repositories Registered' : 'No Matching Repositories'}
          </h3>
          <p>
            {repositories.length === 0
              ? 'Discover repositories inside your DevStation projects or register an existing local Git directory manually.'
              : 'No repositories match your current search or filter.'}
          </p>
          {repositories.length === 0 && gitCli.available ? (
            <div className="ds-git-empty__actions">
              <Button variant="secondary" size="sm" onClick={handleDiscover}>
                <ScanSearch size={13} />
                <span>Discover in Projects</span>
              </Button>
              <Button variant="primary" size="sm" onClick={() => setModalOpen(true)}>
                <Plus size={13} />
                <span>Register Repository</span>
              </Button>
            </div>
          ) : (
            hasFilters && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSearch('');
                  setScopeFilter('all');
                }}
              >
                <RotateCcw size={13} />
                <span>Clear Filters</span>
              </Button>
            )
          )}
        </div>
      ) : (
        <div className="ds-git-grid">
          {filtered.map((repo) => (
            <RepositoryCard
              key={repo.id}
              repository={repo}
              onOpenFolder={handleOpenFolder}
              onRefresh={handleRefresh}
            />
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Register Git Repository"
        subtitle="Register an existing local Git repository directory."
        maxWidth={560}
      >
        {modalOpen && (
          <RegisterRepoForm
            projects={projects}
            onClose={() => setModalOpen(false)}
            onRegister={handleRegister}
          />
        )}
      </Modal>
    </div>
  );
}
