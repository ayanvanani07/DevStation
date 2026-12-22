import { ArrowLeft, Pencil, Play, Plus, Search, Square, Trash2, X } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { WorkspaceFormModal } from '../../components/workspaces/WorkspaceFormModal';
import { fetchProjects } from '../../services/projectService';
import { fetchLocalServers, startLocalServer, stopLocalServer } from '../../services/terminalServerService';
import {
  addProjectsToWorkspace,
  deleteWorkspace,
  fetchWorkspaceDetails,
  removeProjectFromWorkspace,
  updateWorkspace,
} from '../../services/workspaceService';
import './WorkspaceDetails.css';

export function WorkspaceDetailsPage() {
  const { workspaceId } = useParams();
  const navigate = useNavigate();

  const [workspace, setWorkspace] = useState(null);
  const [allProjects, setAllProjects] = useState([]);
  const [workspaceServers, setWorkspaceServers] = useState([]);
  const [search, setSearch] = useState('');
  const [selectedAddId, setSelectedAddId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const reloadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [wsData, projList] = await Promise.all([
        fetchWorkspaceDetails(workspaceId),
        fetchProjects(),
      ]);
      setWorkspace(wsData);
      setAllProjects(projList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load workspace.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchWorkspaceDetails(workspaceId),
      fetchProjects(),
      fetchLocalServers().catch(() => []),
    ])
      .then(([wsData, projList, srvList]) => {
        if (!active) return;
        setWorkspace(wsData);
        setAllProjects(projList);
        const memberIds = new Set((wsData.projects || []).map((p) => p.id));
        setWorkspaceServers(
          (srvList || []).filter(
            (s) => s.workspace_id === Number(workspaceId) || (s.project_id && memberIds.has(s.project_id))
          )
        );
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load workspace.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [workspaceId]);

  const unassignedProjects = useMemo(() => {
    const memberIds = new Set((workspace?.projects || []).map((p) => p.id));
    return allProjects.filter((p) => !memberIds.has(p.id));
  }, [workspace, allProjects]);

  const filteredProjects = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = workspace?.projects || [];
    if (!q) return list;
    return list.filter((p) =>
      `${p.name} ${p.path} ${p.primary_technology}`.toLowerCase().includes(q)
    );
  }, [workspace, search]);

  const handleAddProject = async () => {
    if (!selectedAddId) return;
    setNotice(null);
    try {
      const updated = await addProjectsToWorkspace(workspace.id, [Number(selectedAddId)]);
      setWorkspace(updated);
      setSelectedAddId('');
      setNotice('Project added to workspace.');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to add project.');
    }
  };

  const handleRemoveProject = async (projectId) => {
    setNotice(null);
    try {
      const updated = await removeProjectFromWorkspace(workspace.id, projectId);
      setWorkspace(updated);
      setNotice('Project removed from workspace.');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to remove project.');
    }
  };

  const handleEdit = async (payload) => {
    const updated = await updateWorkspace(workspace.id, payload);
    setWorkspace(updated);
    setNotice('Workspace details updated.');
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await deleteWorkspace(workspace.id);
      navigate('/workspaces');
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to delete workspace.');
      setDeleting(false);
      setDeleteOpen(false);
    }
  };

  if (loading) {
    return (
      <Card title="Workspace Details">
        <div className="ds-projects__state">Loading workspace...</div>
      </Card>
    );
  }

  if (error || !workspace) {
    return (
      <Card title="Unable to Load Workspace">
        <div className="ds-projects__empty">
          <p>{error || 'Workspace not found.'}</p>
          <div className="ds-alert__actions">
            <Button variant="secondary" size="sm" onClick={reloadData}>
              Retry
            </Button>
            <Link to="/workspaces">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={14} />
                <span>Back to Workspaces</span>
              </Button>
            </Link>
          </div>
        </div>
      </Card>
    );
  }

  return (
    <div className="ds-ws-detail">
      <div className="ds-project-detail__top">
        <div className="ds-project-detail__heading">
          <Link to="/workspaces" className="ds-back-link">
            <ArrowLeft size={14} />
            <span>Workspaces</span>
          </Link>
          <div className="ds-project-detail__title-row">
            <h2 className="ds-project-detail__title">{workspace.name}</h2>
            {workspace.is_default && <Badge variant="active">Default</Badge>}
            <Badge variant="muted">{workspace.project_count} projects</Badge>
          </div>
          <p className="ds-detail-text">
            {workspace.description || 'No workspace description provided.'}
          </p>
        </div>

        <div className="ds-project-detail__actions">
          <Button variant="secondary" size="sm" onClick={() => setEditOpen(true)}>
            <Pencil size={13} />
            <span>Edit Workspace</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setDeleteOpen(true)}
            className="ds-confirm__danger-btn"
          >
            <Trash2 size={13} />
            <span>Delete Workspace</span>
          </Button>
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

      <div className="ds-ws-detail__controls">
        <div className="ds-projects__search-wrap">
          <Search size={14} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            placeholder="Search projects in this workspace..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search workspace projects"
          />
        </div>

        <div className="ds-ws-detail__add">
          <select
            className="ds-input ds-ws-detail__select"
            value={selectedAddId}
            onChange={(e) => setSelectedAddId(e.target.value)}
            aria-label="Select project to add"
          >
            <option value="">
              {unassignedProjects.length === 0
                ? 'All registered projects assigned'
                : 'Select registered project...'}
            </option>
            {unassignedProjects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.primary_technology})
              </option>
            ))}
          </select>
          <Button
            variant="primary"
            size="md"
            onClick={handleAddProject}
            disabled={!selectedAddId}
          >
            <Plus size={14} />
            <span>Add Project</span>
          </Button>
        </div>
      </div>

      <Card title="Workspace Projects" subtitle="Projects assigned to this workspace">
        {filteredProjects.length === 0 ? (
          <div className="ds-projects__state">
            {workspace.projects.length === 0
              ? 'No projects have been added to this workspace yet.'
              : 'No workspace projects match your search.'}
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Path</th>
                  <th>Technology</th>
                  <th>Git</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredProjects.map((proj) => (
                  <tr key={proj.id}>
                    <td>
                      <Link to={`/projects/${proj.id}`} className="ds-table__link">
                        {proj.name}
                      </Link>
                    </td>
                    <td className="mono ds-truncate" title={proj.path}>
                      {proj.path}
                    </td>
                    <td>
                      <Badge variant="active">{proj.primary_technology}</Badge>
                    </td>
                    <td className="mono">{proj.has_git ? proj.git_branch || 'repo' : '—'}</td>
                    <td>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRemoveProject(proj.id)}
                        title="Remove project from workspace"
                      >
                        <X size={13} />
                        <span>Remove</span>
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card
        title="Workspace Local Servers"
        subtitle="Servers associated with this workspace or its member projects"
        action={
          <Link to="/server-groups" className="ds-btn ds-btn--secondary ds-btn--sm">
            Server Groups
          </Link>
        }
      >
        {workspaceServers.length === 0 ? (
          <div className="ds-projects__state">No local servers associated with projects in this workspace yet.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Server</th>
                  <th>Command</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {workspaceServers.map((srv) => (
                  <tr key={srv.id}>
                    <td>
                      <Link to={`/servers/${srv.id}`} className="ds-table__link">
                        {srv.name}
                      </Link>
                    </td>
                    <td className="mono">{srv.startup_command}</td>
                    <td><Badge variant={srv.status === 'running' ? 'success' : 'neutral'}>{srv.status}</Badge></td>
                    <td>
                      {srv.status === 'running' ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={async () => {
                            const updated = await stopLocalServer(srv.id);
                            setWorkspaceServers((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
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
                            setWorkspaceServers((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
                          }}
                        >
                          <Play size={12} /> Start
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <WorkspaceFormModal
        open={editOpen}
        mode="edit"
        initialWorkspace={workspace}
        onClose={() => setEditOpen(false)}
        onSubmit={handleEdit}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete Workspace"
        message={`Delete workspace '${workspace.name}'?`}
        detail="Only the workspace group is deleted. All projects inside it remain registered in DevStation and untouched on disk."
        confirmLabel="Delete Workspace"
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteOpen(false)}
      />
    </div>
  );
}
