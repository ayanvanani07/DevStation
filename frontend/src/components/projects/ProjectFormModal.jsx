import { FolderSearch, ScanSearch } from 'lucide-react';
import { useState } from 'react';
import { inspectProjectPath } from '../../services/projectService';
import { Modal } from '../common/Modal';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './ProjectFormModal.css';

const CATEGORIES = ['application', 'web', 'backend', 'desktop', 'cli', 'library', 'data', 'other'];

function ProjectFormBody({ mode, initialProject, workspaces, onClose, onSubmit }) {
  const isEdit = mode === 'edit' && Boolean(initialProject);

  const [path, setPath] = useState(isEdit ? initialProject.path || '' : '');
  const [name, setName] = useState(isEdit ? initialProject.name || '' : '');
  const [description, setDescription] = useState(isEdit ? initialProject.description || '' : '');
  const [category, setCategory] = useState(isEdit ? initialProject.category || 'application' : 'application');
  const [primaryTechnology, setPrimaryTechnology] = useState(
    isEdit ? initialProject.primary_technology || '' : ''
  );
  const [tagsInput, setTagsInput] = useState(
    isEdit ? (initialProject.tags || []).join(', ') : ''
  );
  const [gitRemoteUrl, setGitRemoteUrl] = useState(
    isEdit ? initialProject.git_remote_url || '' : ''
  );
  const [workspaceId, setWorkspaceId] = useState('');
  const [isFavorite, setIsFavorite] = useState(
    isEdit ? Boolean(initialProject.is_favorite) : false
  );

  const [inspecting, setInspecting] = useState(false);
  const [inspection, setInspection] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const runInspection = async (targetPath) => {
    const trimmed = (targetPath || '').trim();
    if (!trimmed) {
      setError('Enter or select a project directory first.');
      return;
    }
    setInspecting(true);
    setError(null);
    try {
      const result = await inspectProjectPath(trimmed);
      setInspection(result);
      if (!name.trim()) {
        setName(result.suggested_name || '');
      }
      if (!primaryTechnology.trim() && result.primary_technology) {
        setPrimaryTechnology(result.primary_technology);
      }
      if (!gitRemoteUrl.trim() && result.git_remote_url) {
        setGitRemoteUrl(result.git_remote_url);
      }
    } catch (err) {
      setInspection(null);
      setError(err instanceof Error ? err.message : 'Unable to inspect directory.');
    } finally {
      setInspecting(false);
    }
  };

  const handleBrowseDirectory = async () => {
    if (!window.devstationDesktop?.selectDirectory) {
      setError('Native folder picker is only available inside the Electron desktop app.');
      return;
    }
    try {
      const result = await window.devstationDesktop.selectDirectory();
      if (!result.canceled && result.path) {
        setPath(result.path);
        await runInspection(result.path);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to open folder picker.');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    const parsedTags = tagsInput
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    if (mode === 'create' && !path.trim()) {
      setError('Project directory path is required.');
      return;
    }

    if (mode === 'edit' && !name.trim()) {
      setError('Project name is required.');
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'create') {
        await onSubmit({
          path: path.trim(),
          name: name.trim() || null,
          description: description.trim() || null,
          category,
          primary_technology: primaryTechnology.trim() || null,
          tags: parsedTags,
          git_remote_url: gitRemoteUrl.trim() || null,
          is_favorite: isFavorite,
          workspace_id: workspaceId ? Number(workspaceId) : null,
        });
      } else {
        await onSubmit({
          name: name.trim(),
          description: description.trim() || '',
          category,
          primary_technology: primaryTechnology.trim() || 'unknown',
          tags: parsedTags,
          git_remote_url: gitRemoteUrl.trim() || '',
          is_favorite: isFavorite,
        });
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save project.');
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

      {mode === 'create' && (
        <div className="ds-form__field">
          <label htmlFor="project-path">Project Directory</label>
          <div className="ds-form__path-row">
            <input
              id="project-path"
              type="text"
              className="ds-input mono"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder="D:\Projects\my-app"
              required
            />
            {typeof window !== 'undefined' && window.devstationDesktop?.selectDirectory && (
              <Button variant="secondary" size="md" onClick={handleBrowseDirectory}>
                <FolderSearch size={14} />
                <span>Browse</span>
              </Button>
            )}
            <Button
              variant="secondary"
              size="md"
              onClick={() => runInspection(path)}
              disabled={inspecting || !path.trim()}
            >
              <ScanSearch size={14} />
              <span>{inspecting ? 'Inspecting...' : 'Inspect'}</span>
            </Button>
          </div>
        </div>
      )}

      {inspection && (
        <div className="ds-inspect-box">
          <div className="ds-inspect-box__row">
            <span className="ds-inspect-box__label">Read-only Inspection</span>
            {inspection.already_registered && (
              <Badge variant="error">Already Registered</Badge>
            )}
          </div>
          <div className="ds-inspect-box__badges">
            <Badge variant="active">{inspection.primary_technology}</Badge>
            {inspection.detected_technologies.map((tech) => (
              <Badge key={tech} variant="muted">
                {tech}
              </Badge>
            ))}
            {inspection.detected_frameworks.map((fw) => (
              <Badge key={fw} variant="muted">
                {fw}
              </Badge>
            ))}
            {inspection.has_git && (
              <Badge variant="muted">Git ({inspection.git_branch || 'repo'})</Badge>
            )}
          </div>
        </div>
      )}

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="project-name">Project Name</label>
          <input
            id="project-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Auto-detected if left blank"
            required={mode === 'edit'}
          />
        </div>

        <div className="ds-form__field">
          <label htmlFor="project-category">Category</label>
          <select
            id="project-category"
            className="ds-input"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="project-tech">Main Technology</label>
          <input
            id="project-tech"
            type="text"
            className="ds-input"
            value={primaryTechnology}
            onChange={(e) => setPrimaryTechnology(e.target.value)}
            placeholder="Auto-detected or unknown"
          />
        </div>

        <div className="ds-form__field">
          <label htmlFor="project-tags">Tags (comma-separated)</label>
          <input
            id="project-tags"
            type="text"
            className="ds-input"
            value={tagsInput}
            onChange={(e) => setTagsInput(e.target.value)}
            placeholder="api, electron, internal"
          />
        </div>
      </div>

      <div className="ds-form__field">
        <label htmlFor="project-desc">Description</label>
        <textarea
          id="project-desc"
          className="ds-input ds-textarea"
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Brief description of what this project does"
        />
      </div>

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="project-git-remote">Git Remote URL (optional)</label>
          <input
            id="project-git-remote"
            type="text"
            className="ds-input mono"
            value={gitRemoteUrl}
            onChange={(e) => setGitRemoteUrl(e.target.value)}
            placeholder="https://github.com/..."
          />
        </div>

        {mode === 'create' && (
          <div className="ds-form__field">
            <label htmlFor="project-workspace">Assign to Workspace (optional)</label>
            <select
              id="project-workspace"
              className="ds-input"
              value={workspaceId}
              onChange={(e) => setWorkspaceId(e.target.value)}
            >
              <option value="">None</option>
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <label className="ds-checkbox">
        <input
          type="checkbox"
          checked={isFavorite}
          onChange={(e) => setIsFavorite(e.target.checked)}
        />
        <span>Mark as favorite</span>
      </label>

      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button
          type="submit"
          variant="primary"
          size="md"
          disabled={submitting || Boolean(inspection?.already_registered)}
        >
          {submitting
            ? 'Saving...'
            : mode === 'create'
              ? 'Register Project'
              : 'Save Changes'}
        </Button>
      </div>
    </form>
  );
}

export function ProjectFormModal({
  open,
  mode = 'create',
  initialProject = null,
  workspaces = [],
  onClose,
  onSubmit,
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={mode === 'create' ? 'Register Local Project' : 'Edit Project Details'}
      subtitle={
        mode === 'create'
          ? 'Register an existing directory without moving, copying, or modifying project files.'
          : 'Update project metadata stored in DevStation.'
      }
      maxWidth={640}
    >
      {open && (
        <ProjectFormBody
          key={`${mode}-${initialProject?.id || 'new'}`}
          mode={mode}
          initialProject={initialProject}
          workspaces={workspaces}
          onClose={onClose}
          onSubmit={onSubmit}
        />
      )}
    </Modal>
  );
}
