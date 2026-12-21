import {
  FolderOpen,
  Grid,
  List,
  Plus,
  Search,
  Star,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ProjectCard } from '../../components/projects/ProjectCard';
import { ProjectFormModal } from '../../components/projects/ProjectFormModal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createProject,
  fetchProjects,
  openProjectFolder,
  toggleProjectFavorite,
} from '../../services/projectService';
import { fetchWorkspaces } from '../../services/workspaceService';
import './Projects.css';

export function ProjectsPage() {
  const [projects, setProjects] = useState([]);
  const [workspaces, setWorkspaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionNotice, setActionNotice] = useState(null);

  const [search, setSearch] = useState('');
  const [technology, setTechnology] = useState('all');
  const [category, setCategory] = useState('all');
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [sortBy, setSortBy] = useState('updated_at');
  const [viewMode, setViewMode] = useState('grid');
  const [modalOpen, setModalOpen] = useState(false);

  const reloadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [projectList, workspaceList] = await Promise.all([
        fetchProjects({ sort_by: sortBy }),
        fetchWorkspaces(),
      ]);
      setProjects(projectList);
      setWorkspaces(workspaceList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load projects.');
    } finally {
      setLoading(false);
    }
  }, [sortBy]);

  useEffect(() => {
    let active = true;
    Promise.all([fetchProjects({ sort_by: sortBy }), fetchWorkspaces()])
      .then(([projectList, workspaceList]) => {
        if (!active) return;
        setProjects(projectList);
        setWorkspaces(workspaceList);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load projects.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sortBy]);

  const technologyOptions = useMemo(() => {
    const set = new Set();
    projects.forEach((p) => {
      if (p.primary_technology) set.add(p.primary_technology);
      (p.detected_technologies || []).forEach((t) => set.add(t));
      (p.detected_frameworks || []).forEach((f) => set.add(f));
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [projects]);

  const categoryOptions = useMemo(() => {
    const set = new Set(projects.map((p) => p.category).filter(Boolean));
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [projects]);

  const filteredProjects = useMemo(() => {
    const q = search.trim().toLowerCase();
    return projects.filter((p) => {
      if (favoriteOnly && !p.is_favorite) return false;
      if (category !== 'all' && p.category !== category) return false;
      if (technology !== 'all') {
        const pool = new Set([
          p.primary_technology,
          ...(p.detected_technologies || []),
          ...(p.detected_frameworks || []),
        ]);
        if (!pool.has(technology)) return false;
      }
      if (q) {
        const haystack = [
          p.name,
          p.path,
          p.description || '',
          p.primary_technology,
          ...(p.detected_technologies || []),
          ...(p.detected_frameworks || []),
          ...(p.tags || []),
        ]
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [projects, search, technology, category, favoriteOnly]);

  const recentProjects = useMemo(() => {
    return projects
      .filter((p) => Boolean(p.last_opened_at))
      .sort((a, b) => new Date(b.last_opened_at) - new Date(a.last_opened_at))
      .slice(0, 4);
  }, [projects]);

  const handleCreateProject = async (payload) => {
    await createProject(payload);
    await reloadData();
  };

  const handleToggleFavorite = async (project) => {
    try {
      const updated = await toggleProjectFavorite(project.id, !project.is_favorite);
      setProjects((prev) => prev.map((p) => (p.id === project.id ? updated : p)));
    } catch (err) {
      setActionNotice(err instanceof Error ? err.message : 'Unable to update favorite status.');
    }
  };

  const handleOpenFolder = async (project) => {
    setActionNotice(null);
    try {
      const res = await openProjectFolder(project.id);
      setActionNotice(res.message);
      await reloadData();
    } catch (err) {
      setActionNotice(err instanceof Error ? err.message : 'Unable to open folder.');
    }
  };

  return (
    <div className="ds-projects">
      <div className="ds-projects__toolbar">
        <div className="ds-projects__search-wrap">
          <Search size={14} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            placeholder="Search projects by name, path, framework, or tag..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search projects"
          />
        </div>

        <div className="ds-projects__controls">
          <select
            className="ds-input ds-projects__select"
            value={technology}
            onChange={(e) => setTechnology(e.target.value)}
            aria-label="Filter by technology"
          >
            <option value="all">All Technologies</option>
            {technologyOptions.map((tech) => (
              <option key={tech} value={tech}>
                {tech}
              </option>
            ))}
          </select>

          <select
            className="ds-input ds-projects__select"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            aria-label="Filter by category"
          >
            <option value="all">All Categories</option>
            {categoryOptions.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <select
            className="ds-input ds-projects__select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort projects"
          >
            <option value="updated_at">Sort: Recently Updated</option>
            <option value="last_opened">Sort: Recently Opened</option>
            <option value="name">Sort: Name</option>
            <option value="created_at">Sort: Date Registered</option>
          </select>

          <Button
            variant={favoriteOnly ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setFavoriteOnly((prev) => !prev)}
            aria-pressed={favoriteOnly}
          >
            <Star size={13} fill={favoriteOnly ? 'currentColor' : 'none'} />
            <span>Favorites</span>
          </Button>

          <div className="ds-view-toggle" role="group" aria-label="View mode">
            <button
              type="button"
              className={`ds-view-toggle__btn ${viewMode === 'grid' ? 'is-active' : ''}`}
              onClick={() => setViewMode('grid')}
              aria-label="Grid view"
            >
              <Grid size={14} />
            </button>
            <button
              type="button"
              className={`ds-view-toggle__btn ${viewMode === 'list' ? 'is-active' : ''}`}
              onClick={() => setViewMode('list')}
              aria-label="List view"
            >
              <List size={14} />
            </button>
          </div>

          <Button variant="primary" size="md" onClick={() => setModalOpen(true)}>
            <Plus size={14} />
            <span>Register Project</span>
          </Button>
        </div>
      </div>

      {actionNotice && (
        <div className="ds-notice" role="status">
          <span>{actionNotice}</span>
          <button type="button" className="ds-notice__close" onClick={() => setActionNotice(null)}>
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

      {!loading && recentProjects.length > 0 && !search && technology === 'all' && category === 'all' && !favoriteOnly && (
        <section className="ds-recent-strip">
          <h2 className="ds-section-heading">Recently Opened</h2>
          <div className="ds-recent-strip__items">
            {recentProjects.map((proj) => (
              <Link key={proj.id} to={`/projects/${proj.id}`} className="ds-recent-chip">
                <span className="ds-recent-chip__name">{proj.name}</span>
                <Badge variant="muted">{proj.primary_technology}</Badge>
              </Link>
            ))}
          </div>
        </section>
      )}

      {loading ? (
        <Card title="Projects">
          <div className="ds-projects__state">Loading registered projects...</div>
        </Card>
      ) : filteredProjects.length === 0 ? (
        <Card title="No Projects Found">
          <div className="ds-projects__empty">
            <p>
              {projects.length === 0
                ? 'No local projects are registered in DevStation yet.'
                : 'No projects match your current search or filter criteria.'}
            </p>
            {projects.length === 0 && (
              <Button variant="primary" size="sm" onClick={() => setModalOpen(true)}>
                <Plus size={14} />
                <span>Register Your First Project</span>
              </Button>
            )}
          </div>
        </Card>
      ) : viewMode === 'grid' ? (
        <div className="ds-projects__grid">
          {filteredProjects.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              onToggleFavorite={handleToggleFavorite}
              onOpenFolder={handleOpenFolder}
            />
          ))}
        </div>
      ) : (
        <Card>
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Path</th>
                  <th>Technology</th>
                  <th>Frameworks</th>
                  <th>Git</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredProjects.map((project) => (
                  <tr key={project.id}>
                    <td>
                      <Link to={`/projects/${project.id}`} className="ds-table__link">
                        {project.name}
                      </Link>
                    </td>
                    <td className="mono ds-truncate" title={project.path}>
                      {project.path}
                    </td>
                    <td>
                      <Badge variant="active">{project.primary_technology}</Badge>
                    </td>
                    <td>{(project.detected_frameworks || []).join(', ') || '—'}</td>
                    <td className="mono">
                      {project.has_git ? project.git_branch || 'repo' : '—'}
                    </td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleToggleFavorite(project)}
                          aria-label={`Favorite ${project.name}`}
                        >
                          <Star
                            size={13}
                            fill={project.is_favorite ? 'currentColor' : 'none'}
                          />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleOpenFolder(project)}
                          aria-label={`Open folder for ${project.name}`}
                        >
                          <FolderOpen size={13} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <ProjectFormModal
        open={modalOpen}
        mode="create"
        workspaces={workspaces}
        onClose={() => setModalOpen(false)}
        onSubmit={handleCreateProject}
      />
    </div>
  );
}
