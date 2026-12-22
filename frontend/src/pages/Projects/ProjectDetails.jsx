import {
  ArrowLeft,
  Code2,
  FolderOpen,
  GitBranch,
  Pencil,
  Play,
  RefreshCw,
  Square,
  Star,
  Terminal as TerminalIcon,
  Trash2,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { ProjectFormModal } from '../../components/projects/ProjectFormModal';
import { StructureBrowser } from '../../components/projects/StructureBrowser';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  deleteProject,
  fetchProjectDetails,
  fetchProjectGit,
  openProjectEditor,
  openProjectFolder,
  refreshProject,
  toggleProjectFavorite,
  updateProject,
} from '../../services/projectService';
import {
  discoverLocalServers,
  fetchLocalServers,
  startLocalServer,
  stopLocalServer,
  createLocalServer,
} from '../../services/terminalServerService';
import './ProjectDetails.css';

const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'technologies', label: 'Technologies' },
  { id: 'servers', label: 'Terminal & Servers' },
  { id: 'structure', label: 'Project Structure' },
  { id: 'git', label: 'Git Information' },
  { id: 'settings', label: 'Project Settings' },
  { id: 'activity', label: 'Activity' },
];

export function ProjectDetailsPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [gitInfo, setGitInfo] = useState(null);
  const [projectServers, setProjectServers] = useState([]);
  const [discoveredServers, setDiscoveredServers] = useState([]);
  const [activeTab, setActiveTab] = useState('overview');
  const [selectedEditor, setSelectedEditor] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [confirmRemoveOpen, setConfirmRemoveOpen] = useState(false);
  const [removing, setRemoving] = useState(false);

  const reloadProject = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [detailData, gitData] = await Promise.all([
        fetchProjectDetails(projectId),
        fetchProjectGit(projectId),
      ]);
      setProject(detailData);
      setGitInfo(gitData);
      if (detailData.available_editors?.length > 0 && !selectedEditor) {
        setSelectedEditor(detailData.available_editors[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load project details.');
    } finally {
      setLoading(false);
    }
  }, [projectId, selectedEditor]);

  useEffect(() => {
    let active = true;
    Promise.all([fetchProjectDetails(projectId), fetchProjectGit(projectId)])
      .then(([detailData, gitData]) => {
        if (!active) return;
        setProject(detailData);
        setGitInfo(gitData);
        if (detailData.available_editors?.length > 0) {
          setSelectedEditor((prev) => prev || detailData.available_editors[0].id);
        }
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load project details.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setNotice(null);
    try {
      const updated = await refreshProject(projectId);
      const gitData = await fetchProjectGit(projectId);
      setProject(updated);
      setGitInfo(gitData);
      setNotice('Project technology and Git inspection refreshed.');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to refresh inspection.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleToggleFavorite = async () => {
    if (!project) return;
    try {
      const updated = await toggleProjectFavorite(project.id, !project.is_favorite);
      setProject(updated);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to update favorite.');
    }
  };

  const handleOpenFolder = async () => {
    setNotice(null);
    try {
      const res = await openProjectFolder(project.id);
      setNotice(res.message);
      await reloadProject();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to open project folder.');
    }
  };

  const handleOpenEditor = async () => {
    setNotice(null);
    try {
      const res = await openProjectEditor(project.id, selectedEditor || null);
      setNotice(res.message);
      await reloadProject();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to launch code editor.');
    }
  };

  const handleUpdate = async (payload) => {
    const updated = await updateProject(project.id, payload);
    setProject(updated);
    setNotice('Project details updated.');
  };

  const handleRemove = async () => {
    setRemoving(true);
    try {
      await deleteProject(project.id);
      navigate('/projects');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Failed to remove project.');
      setRemoving(false);
      setConfirmRemoveOpen(false);
    }
  };

  if (loading) {
    return (
      <Card title="Project Details">
        <div className="ds-projects__state">Loading project details...</div>
      </Card>
    );
  }

  if (error || !project) {
    return (
      <Card title="Unable to Load Project">
        <div className="ds-projects__empty">
          <p>{error || 'Project was not found.'}</p>
          <Link to="/projects">
            <Button variant="secondary" size="sm">
              <ArrowLeft size={14} />
              <span>Back to Projects</span>
            </Button>
          </Link>
        </div>
      </Card>
    );
  }

  const editors = project.available_editors || [];

  return (
    <div className="ds-project-detail">
      <div className="ds-project-detail__top">
        <div className="ds-project-detail__heading">
          <Link to="/projects" className="ds-back-link">
            <ArrowLeft size={14} />
            <span>Projects</span>
          </Link>
          <div className="ds-project-detail__title-row">
            <h2 className="ds-project-detail__title">{project.name}</h2>
            <Badge variant="active">{project.primary_technology}</Badge>
            <Badge variant="muted">{project.category}</Badge>
          </div>
          <p className="ds-project-detail__path mono">{project.path}</p>
        </div>

        <div className="ds-project-detail__actions">
          <Button variant="secondary" size="sm" onClick={handleToggleFavorite}>
            <Star size={13} fill={project.is_favorite ? 'currentColor' : 'none'} />
            <span>{project.is_favorite ? 'Favorited' : 'Favorite'}</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw size={13} />
            <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={handleOpenFolder}>
            <FolderOpen size={13} />
            <span>Open Folder</span>
          </Button>
          <Link to={`/terminal?projectId=${project.id}`} className="ds-btn ds-btn--secondary ds-btn--sm">
            <TerminalIcon size={13} />
            <span>Open Terminal</span>
          </Link>

          {editors.length > 0 ? (
            <div className="ds-editor-launch">
              <select
                className="ds-input ds-editor-launch__select"
                value={selectedEditor}
                onChange={(e) => setSelectedEditor(e.target.value)}
                aria-label="Select installed code editor"
              >
                {editors.map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    {ed.name}
                  </option>
                ))}
              </select>
              <Button variant="primary" size="sm" onClick={handleOpenEditor}>
                <Code2 size={13} />
                <span>Open Editor</span>
              </Button>
            </div>
          ) : (
            <Badge variant="muted">No Supported Editor Detected</Badge>
          )}
        </div>
      </div>

      {notice && (
        <div className="ds-notice" role="status">
          <span>{notice}</span>
          <button type="button" className="ds-notice__close" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      <nav className="ds-tabs" aria-label="Project sections">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`ds-tab ${activeTab === tab.id ? 'is-active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      <div key={activeTab} className="ds-section-animate">

      {activeTab === 'overview' && (
        <div className="ds-detail-grid">
          <Card title="Summary" subtitle="Stored project metadata">
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>Directory</dt>
                <dd className="mono">{project.path}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Category</dt>
                <dd>{project.category}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Primary Tech</dt>
                <dd>{project.primary_technology}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Package Manager</dt>
                <dd className="mono">{project.package_manager || 'Unknown'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Last Opened</dt>
                <dd className="mono">
                  {project.last_opened_at
                    ? new Date(project.last_opened_at).toLocaleString()
                    : 'Never'}
                </dd>
              </div>
            </dl>
          </Card>

          <Card title="Description & Tags" subtitle="Workspaces and classification">
            <div className="ds-detail-stack">
              <p className="ds-detail-text">
                {project.description || 'No description provided.'}
              </p>
              <div>
                <div className="ds-section-heading">Tags</div>
                <div className="ds-project-card__badges">
                  {(project.tags || []).length > 0 ? (
                    project.tags.map((tag) => (
                      <Badge key={tag} variant="muted">
                        {tag}
                      </Badge>
                    ))
                  ) : (
                    <span className="ds-muted-text">No tags assigned.</span>
                  )}
                </div>
              </div>
              <div>
                <div className="ds-section-heading">Workspaces</div>
                <div className="ds-project-card__badges">
                  {(project.workspaces || []).length > 0 ? (
                    project.workspaces.map((ws) => (
                      <Link key={ws.id} to={`/workspaces/${ws.id}`}>
                        <Badge variant="active">{ws.name}</Badge>
                      </Link>
                    ))
                  ) : (
                    <span className="ds-muted-text">Not assigned to any workspace.</span>
                  )}
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'technologies' && (
        <Card
          title="Detected Technologies"
          subtitle="Read-only inspection from project manifests and repository structure"
        >
          {(project.technologies || []).length === 0 ? (
            <div className="ds-projects__state">
              No recognizable language or framework manifests were detected (reported as unknown).
            </div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Technology</th>
                    <th>Category</th>
                    <th>Version</th>
                    <th>Detection Source</th>
                  </tr>
                </thead>
                <tbody>
                  {project.technologies.map((tech) => (
                    <tr key={`${tech.name}-${tech.category}-${tech.detection_source}`}>
                      <td>{tech.name}</td>
                      <td>
                        <Badge variant="muted">{tech.category}</Badge>
                      </td>
                      <td className="mono">{tech.version || '—'}</td>
                      <td className="mono">{tech.detection_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {activeTab === 'structure' && (
        <Card
          title="Project Structure"
          subtitle="Read-only directory browser restricted to this registered project root"
        >
          <StructureBrowser projectId={project.id} />
        </Card>
      )}

      {activeTab === 'git' && (
        <Card
          title="Git Repository"
          subtitle="Inspected safely using local Git CLI"
          action={<GitBranch size={16} className="ds-overview__card-icon" />}
        >
          {!gitInfo?.is_git_repo ? (
            <div className="ds-projects__state">
              No Git repository was detected in this directory.
            </div>
          ) : gitInfo.error ? (
            <div className="ds-form__error">{gitInfo.error}</div>
          ) : (
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>Current Branch</dt>
                <dd className="mono">{gitInfo.branch || 'HEAD'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Working Tree</dt>
                <dd>
                  <Badge variant={gitInfo.is_dirty ? 'active' : 'muted'}>
                    {gitInfo.is_dirty
                      ? `${gitInfo.changed_files_count} changed (${gitInfo.staged_count} staged, ${gitInfo.untracked_count} untracked)`
                      : 'Clean'}
                  </Badge>
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Latest Commit</dt>
                <dd className="mono">
                  {gitInfo.last_commit
                    ? `${gitInfo.last_commit.short_hash} — ${gitInfo.last_commit.message}`
                    : 'No commits yet'}
                </dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>Remotes</dt>
                <dd className="mono">
                  {gitInfo.remotes?.length > 0
                    ? gitInfo.remotes.map((r) => `${r.name}: ${r.url}`).join(' | ')
                    : 'None configured'}
                </dd>
              </div>
            </dl>
          )}
          {gitInfo?.is_git_repo && (
            <div style={{ marginTop: 14 }}>
              <Link to="/git" className="ds-btn ds-btn--secondary ds-btn--sm">
                <GitBranch size={13} /> Open Git Workspace
              </Link>
            </div>
          )}
        </Card>
      )}

      {activeTab === 'servers' && (
        <div className="ds-detail-grid">
          <Card
            title="Project Local Servers"
            subtitle="Registered dev servers scoped to this project"
            action={
              <Button
                variant="secondary"
                size="sm"
                onClick={async () => {
                  const [srvList, candList] = await Promise.all([
                    fetchLocalServers({ project_id: project.id }),
                    discoverLocalServers(project.id),
                  ]);
                  setProjectServers(srvList || []);
                  setDiscoveredServers(candList || []);
                }}
              >
                <RefreshCw size={12} /> Scan & Refresh
              </Button>
            }
          >
            {projectServers.length === 0 ? (
              <div className="ds-projects__state">
                No registered local servers for this project yet. Click <strong>Scan &amp; Refresh</strong> above or visit{' '}
                <Link to="/servers">Local Servers</Link>.
              </div>
            ) : (
              <div className="ds-detail-stack">
                {projectServers.map((srv) => (
                  <div key={srv.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid #27272a' }}>
                    <div>
                      <Link to={`/servers/${srv.id}`} className="ds-table__link">
                        <strong>{srv.name}</strong>
                      </Link>
                      <div className="mono" style={{ fontSize: 12 }}>{srv.startup_command}</div>
                    </div>
                    <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                      <Badge variant={srv.status === 'running' ? 'success' : 'neutral'}>{srv.status}</Badge>
                      {srv.status === 'running' ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={async () => {
                            const updated = await stopLocalServer(srv.id);
                            setProjectServers((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
                          }}
                        >
                          <Square size={12} /> Stop
                        </Button>
                      ) : (
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={async () => {
                            const updated = await startLocalServer(srv.id);
                            setProjectServers((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
                          }}
                        >
                          <Play size={12} /> Start
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {discoveredServers.filter((c) => !c.already_registered).length > 0 && (
              <div style={{ marginTop: 14 }}>
                <div className="ds-section-heading">Discovered Candidates</div>
                {discoveredServers
                  .filter((c) => !c.already_registered)
                  .map((cand) => (
                    <div key={cand.startup_command} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 0' }}>
                      <div>
                        <strong>{cand.suggested_name}</strong>
                        <div className="mono" style={{ fontSize: 12 }}>{cand.startup_command}</div>
                      </div>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={async () => {
                          const created = await createLocalServer({
                            name: cand.suggested_name,
                            project_id: project.id,
                            server_type: cand.server_type,
                            working_directory: cand.working_directory,
                            startup_command: cand.startup_command,
                            expected_port: cand.expected_port,
                            health_check_url: cand.health_check_url,
                          });
                          setProjectServers((prev) => [...prev, created]);
                          setDiscoveredServers((prev) =>
                            prev.map((item) =>
                              item.startup_command === cand.startup_command
                                ? { ...item, already_registered: true }
                                : item
                            )
                          );
                        }}
                      >
                        Register
                      </Button>
                    </div>
                  ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {activeTab === 'settings' && (
        <div className="ds-detail-grid">
          <Card title="Project Metadata" subtitle="Edit registered details">
            <div className="ds-detail-stack">
              <p className="ds-detail-text">
                Update project name, category, primary technology, tags, or remote reference.
              </p>
              <div>
                <Button variant="secondary" size="sm" onClick={() => setEditOpen(true)}>
                  <Pencil size={13} />
                  <span>Edit Project Details</span>
                </Button>
              </div>
            </div>
          </Card>

          <Card title="Unregister Project" subtitle="Remove registration from DevStation">
            <div className="ds-detail-stack">
              <p className="ds-detail-text">
                Removing a project unregisters it from DevStation and its workspace memberships.
                Physical files inside <span className="mono">{project.path}</span> are never
                deleted or altered.
              </p>
              <div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setConfirmRemoveOpen(true)}
                  className="ds-confirm__danger-btn"
                >
                  <Trash2 size={13} />
                  <span>Remove from DevStation</span>
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'activity' && (
        <Card title="Project Activity" subtitle="Recorded DevStation operations for this project">
          {(project.activities || []).length === 0 ? (
            <div className="ds-projects__state">No recorded activity yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Details</th>
                    <th>Timestamp</th>
                  </tr>
                </thead>
                <tbody>
                  {project.activities.map((item) => (
                    <tr key={item.id}>
                      <td className="mono">{item.action}</td>
                      <td>{item.message}</td>
                      <td className="mono">{new Date(item.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
      </div>

      <ProjectFormModal
        open={editOpen}
        mode="edit"
        initialProject={project}
        onClose={() => setEditOpen(false)}
        onSubmit={handleUpdate}
      />

      <ConfirmDialog
        open={confirmRemoveOpen}
        title="Remove Project from DevStation"
        message={`Remove '${project.name}' from DevStation?`}
        detail={`Only the database registration will be deleted. The directory '${project.path}' and all its files will remain untouched on disk.`}
        confirmLabel="Remove Project"
        busy={removing}
        onConfirm={handleRemove}
        onCancel={() => setConfirmRemoveOpen(false)}
      />
    </div>
  );
}
