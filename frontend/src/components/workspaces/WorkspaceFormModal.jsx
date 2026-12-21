import { useState } from 'react';
import { Modal } from '../common/Modal';
import { Button } from '../ui/Button';
import './WorkspaceFormModal.css';

function WorkspaceFormBody({ mode, initialWorkspace, availableProjects, onClose, onSubmit }) {
  const isEdit = mode === 'edit' && Boolean(initialWorkspace);

  const [name, setName] = useState(isEdit ? initialWorkspace.name || '' : '');
  const [description, setDescription] = useState(isEdit ? initialWorkspace.description || '' : '');
  const [isDefault, setIsDefault] = useState(isEdit ? Boolean(initialWorkspace.is_default) : false);
  const [selectedProjectIds, setSelectedProjectIds] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const toggleProject = (projectId) => {
    setSelectedProjectIds((prev) =>
      prev.includes(projectId) ? prev.filter((id) => id !== projectId) : [...prev, projectId]
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Workspace name is required.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const payload =
        mode === 'create'
          ? {
              name: name.trim(),
              description: description.trim() || null,
              is_default: isDefault,
              project_ids: selectedProjectIds,
            }
          : {
              name: name.trim(),
              description: description.trim() || '',
              is_default: isDefault,
            };
      await onSubmit(payload);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save workspace.');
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
        <label htmlFor="ws-name">Workspace Name</label>
        <input
          id="ws-name"
          type="text"
          className="ds-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Personal Development"
          required
        />
      </div>

      <div className="ds-form__field">
        <label htmlFor="ws-desc">Description</label>
        <textarea
          id="ws-desc"
          className="ds-input ds-textarea"
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Projects and tools belonging to this workspace"
        />
      </div>

      {mode === 'create' && availableProjects.length > 0 && (
        <div className="ds-form__field">
          <label>Initial Projects (optional)</label>
          <div className="ds-ws-project-picker">
            {availableProjects.map((project) => (
              <label key={project.id} className="ds-checkbox">
                <input
                  type="checkbox"
                  checked={selectedProjectIds.includes(project.id)}
                  onChange={() => toggleProject(project.id)}
                />
                <span>{project.name}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <label className="ds-checkbox">
        <input
          type="checkbox"
          checked={isDefault}
          onChange={(e) => setIsDefault(e.target.checked)}
        />
        <span>Set as default workspace</span>
      </label>

      <div className="ds-form__actions">
        <Button variant="secondary" size="md" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="md" disabled={submitting}>
          {submitting ? 'Saving...' : mode === 'create' ? 'Create Workspace' : 'Save Changes'}
        </Button>
      </div>
    </form>
  );
}

export function WorkspaceFormModal({
  open,
  mode = 'create',
  initialWorkspace = null,
  availableProjects = [],
  onClose,
  onSubmit,
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={mode === 'create' ? 'Create Workspace' : 'Edit Workspace'}
      subtitle="Group related development projects together without altering disk locations."
      maxWidth={520}
    >
      {open && (
        <WorkspaceFormBody
          key={`${mode}-${initialWorkspace?.id || 'new'}`}
          mode={mode}
          initialWorkspace={initialWorkspace}
          availableProjects={availableProjects}
          onClose={onClose}
          onSubmit={onSubmit}
        />
      )}
    </Modal>
  );
}
