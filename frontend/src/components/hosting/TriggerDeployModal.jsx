import { Rocket } from 'lucide-react';
import { useState } from 'react';
import { Modal } from '../common/Modal';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';

export function TriggerDeployModal({ open, project, busy, onConfirm, onCancel }) {
  const envs = project?.capabilities?.supported_environments || ['production'];
  const [branch, setBranch] = useState(project?.production_branch || '');
  const [environment, setEnvironment] = useState(envs[0] || 'production');

  if (!project) return null;

  const canChangeBranch = Boolean(project.capabilities?.can_deploy_branch);

  const handleSubmit = async (e) => {
    e.preventDefault();
    await onConfirm({
      branch: canChangeBranch ? branch.trim() || null : null,
      environment,
      confirm_deploy: true,
    });
  };

  return (
    <Modal
      open={open}
      title="Confirm Deployment Trigger"
      subtitle="Review target provider, branch, and environment carefully before sending deployment request."
      onClose={onCancel}
      maxWidth={500}
    >
      <form className="ds-form" onSubmit={handleSubmit}>
        <div className="ds-confirm">
          <div className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Hosted Project</dt>
              <dd className="mono">{project.name}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Provider</dt>
              <dd>
                <Badge variant="muted">{project.provider}</Badge>
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Target Environment</dt>
              <dd className="mono">{environment}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Target Branch / Source</dt>
              <dd className="mono">
                {(canChangeBranch ? branch : project.production_branch) || 'Provider default'}
              </dd>
            </div>
          </div>

          <div className="ds-form__grid">
            <div className="ds-form__field">
              <label htmlFor="deploy-env-select">Environment</label>
              <select
                id="deploy-env-select"
                className="ds-input"
                value={environment}
                onChange={(e) => setEnvironment(e.target.value)}
              >
                {envs.map((env) => (
                  <option key={env} value={env}>
                    {env}
                  </option>
                ))}
              </select>
            </div>

            {canChangeBranch && (
              <div className="ds-form__field">
                <label htmlFor="deploy-branch-input">Branch / Git Ref</label>
                <input
                  id="deploy-branch-input"
                  type="text"
                  className="ds-input mono"
                  value={branch}
                  onChange={(e) => setBranch(e.target.value)}
                  placeholder={project.production_branch || 'main'}
                />
              </div>
            )}
          </div>

          <div className="ds-confirm__actions">
            <Button variant="secondary" size="sm" onClick={onCancel} disabled={busy}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" disabled={busy}>
              <Rocket size={13} />
              <span>{busy ? 'Triggering...' : 'Confirm & Deploy'}</span>
            </Button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
