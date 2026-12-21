import { AlertTriangle, FolderSearch, Plus, ScanSearch, Search } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Modal } from '../../components/common/Modal';
import { RepositoryCard } from '../../components/git/RepositoryCard';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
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
        <div className="ds-form__error" role="alert">
          {error}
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
  const [loading, setLoading] = useState(true);
  const [discovering, setDiscovering] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);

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

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return repositories;
    return repositories.filter((r) =>
      `${r.repository_name} ${r.repository_path} ${r.current_branch || ''} ${r.project_name || ''}`
        .toLowerCase()
        .includes(q)
    );
  }, [repositories, search]);

  const handleDiscover = async () => {
    setDiscovering(true);
    setNotice(null);
    try {
      const res = await discoverRepositories();
      setRepositories(res.repositories || []);
      setNotice(
        `Scanned registered projects: ${res.discovered_count} Git repository(s) found, ${res.registered_count} newly registered.`
      );
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Repository discovery failed.');
    } finally {
      setDiscovering(false);
    }
  };

  const handleRegister = async (payload) => {
    await registerRepository(payload);
    await reloadData();
  };

  const handleOpenFolder = async (repo) => {
    try {
      const res = await openRepositoryFolder(repo.id);
      setNotice(res.message);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to open repository folder.');
    }
  };

  const handleRefresh = async (repo) => {
    try {
      await refreshRepository(repo.id);
      await reloadData();
      setNotice(`Refreshed '${repo.repository_name}'.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to refresh repository.');
    }
  };

  return (
    <div className="ds-git-overview">
      <div className="ds-projects__toolbar">
        <div className="ds-projects__search-wrap">
          <Search size={14} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            placeholder="Search repositories by name, path, or branch..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search repositories"
          />
        </div>

        <div className="ds-projects__controls">
          <Button
            variant="secondary"
            size="md"
            onClick={handleDiscover}
            disabled={discovering || !gitCli.available}
          >
            <ScanSearch size={14} />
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

      {!loading && !gitCli.available && (
        <div className="ds-alert ds-alert--error" role="alert">
          <div className="ds-alert__content">
            <AlertTriangle size={18} className="ds-alert__icon" />
            <div>
              <h2 className="ds-alert__title">Git CLI Unavailable</h2>
              <p className="ds-alert__message">
                Git was not detected on PATH. Install Git for Windows and check the Environment
                Manager before using Git operations.
              </p>
            </div>
          </div>
        </div>
      )}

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
          {error}{' '}
          <Button variant="secondary" size="sm" onClick={reloadData}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <Card title="Git Repositories">
          <div className="ds-projects__state">Loading registered repositories...</div>
        </Card>
      ) : filtered.length === 0 ? (
        <Card title="No Repositories Found">
          <div className="ds-projects__empty">
            <p>
              {repositories.length === 0
                ? 'No Git repositories are registered yet. Discover repositories inside your DevStation projects or register one manually.'
                : 'No repositories match your search.'}
            </p>
            {repositories.length === 0 && gitCli.available && (
              <div className="ds-alert__actions">
                <Button variant="secondary" size="sm" onClick={handleDiscover}>
                  Discover in Projects
                </Button>
                <Button variant="primary" size="sm" onClick={() => setModalOpen(true)}>
                  Register Repository
                </Button>
              </div>
            )}
          </div>
        </Card>
      ) : (
        <div className="ds-projects__grid">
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
