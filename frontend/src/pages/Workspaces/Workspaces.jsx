import { Pencil, Plus, Search, Star, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { WorkspaceFormModal } from '../../components/workspaces/WorkspaceFormModal';
import { fetchProjects } from '../../services/projectService';
import {
  createWorkspace,
  deleteWorkspace,
  fetchWorkspaces,
  updateWorkspace,
} from '../../services/workspaceService';
import './Workspaces.css';

export function WorkspacesPage() {
  const [workspaces, setWorkspaces] = useState([]);
  const [projects, setProjects] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [editingWorkspace, setEditingWorkspace] = useState(null);
  const [deletingWorkspace, setDeletingWorkspace] = useState(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  const reloadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [wsList, projList] = await Promise.all([fetchWorkspaces(), fetchProjects()]);
      setWorkspaces(wsList);
      setProjects(projList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load workspaces.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchWorkspaces(), fetchProjects()])
      .then(([wsList, projList]) => {
        if (!active) return;
        setWorkspaces(wsList);
        setProjects(projList);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load workspaces.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filtered = workspaces.filter((ws) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return `${ws.name} ${ws.description || ''}`.toLowerCase().includes(q);
  });

  const handleCreate = async (payload) => {
    await createWorkspace(payload);
    await reloadData();
  };

  const handleEdit = async (payload) => {
    if (!editingWorkspace) return;
    await updateWorkspace(editingWorkspace.id, payload);
    setEditingWorkspace(null);
    await reloadData();
  };

  const handleSetDefault = async (ws) => {
    await updateWorkspace(ws.id, { is_default: !ws.is_default });
    await reloadData();
  };

  const handleDelete = async () => {
    if (!deletingWorkspace) return;
    setDeletingBusy(true);
    try {
      await deleteWorkspace(deletingWorkspace.id);
      setDeletingWorkspace(null);
      await reloadData();
    } finally {
      setDeletingBusy(false);
    }
  };

  return (
    <div className="ds-workspaces">
      <div className="ds-projects__toolbar">
        <div className="ds-projects__search-wrap">
          <Search size={14} className="ds-projects__search-icon" />
          <input
            type="search"
            className="ds-input ds-projects__search"
            placeholder="Search workspaces..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search workspaces"
          />
        </div>

        <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
          <Plus size={14} />
          <span>Create Workspace</span>
        </Button>
      </div>

      {error && (
        <div className="ds-form__error" role="alert">
          {error}{' '}
          <Button variant="secondary" size="sm" onClick={reloadData}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <Card title="Workspaces">
          <div className="ds-projects__state">Loading workspaces...</div>
        </Card>
      ) : filtered.length === 0 ? (
        <Card title="No Workspaces Found">
          <div className="ds-projects__empty">
            <p>
              {workspaces.length === 0
                ? 'No workspaces created yet. Group projects by client, stack, or learning area.'
                : 'No workspaces match your search.'}
            </p>
            {workspaces.length === 0 && (
              <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus size={14} />
                <span>Create First Workspace</span>
              </Button>
            )}
          </div>
        </Card>
      ) : (
        <div className="ds-workspaces__grid">
          {filtered.map((ws) => (
            <article key={ws.id} className="ds-workspace-card">
              <div className="ds-workspace-card__top">
                <div className="ds-workspace-card__title-row">
                  <Link to={`/workspaces/${ws.id}`} className="ds-workspace-card__title">
                    {ws.name}
                  </Link>
                  {ws.is_default && <Badge variant="active">Default</Badge>}
                </div>
                <Badge variant="muted">{ws.project_count} projects</Badge>
              </div>

              <p className="ds-workspace-card__desc">
                {ws.description || 'No description provided.'}
              </p>

              <div className="ds-workspace-card__meta mono">
                Last used:{' '}
                {ws.last_used_at ? new Date(ws.last_used_at).toLocaleString() : 'Never'}
              </div>

              <div className="ds-workspace-card__footer">
                <div className="ds-workspace-card__btns">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleSetDefault(ws)}
                    title={ws.is_default ? 'Unset default' : 'Set as default workspace'}
                  >
                    <Star size={13} fill={ws.is_default ? 'currentColor' : 'none'} />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setEditingWorkspace(ws)}
                    aria-label={`Edit ${ws.name}`}
                  >
                    <Pencil size={13} />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setDeletingWorkspace(ws)}
                    aria-label={`Delete ${ws.name}`}
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
                <Link to={`/workspaces/${ws.id}`}>
                  <Button variant="secondary" size="sm">
                    Open Workspace
                  </Button>
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}

      <WorkspaceFormModal
        open={createOpen}
        mode="create"
        availableProjects={projects}
        onClose={() => setCreateOpen(false)}
        onSubmit={handleCreate}
      />

      <WorkspaceFormModal
        open={Boolean(editingWorkspace)}
        mode="edit"
        initialWorkspace={editingWorkspace}
        onClose={() => setEditingWorkspace(null)}
        onSubmit={handleEdit}
      />

      <ConfirmDialog
        open={Boolean(deletingWorkspace)}
        title="Delete Workspace"
        message={
          deletingWorkspace
            ? `Delete workspace '${deletingWorkspace.name}'?`
            : 'Delete workspace?'
        }
        detail="Deleting a workspace only removes the group. Registered projects inside it and their physical directories remain intact."
        confirmLabel="Delete Workspace"
        busy={deletingBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeletingWorkspace(null)}
      />
    </div>
  );
}
