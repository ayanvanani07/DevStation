import { AlertTriangle, ArrowLeft, ExternalLink, Plus, RefreshCw, Rocket, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { DeploymentStatusBadge } from '../../components/hosting/DeploymentStatusBadge';
import { TriggerDeployModal } from '../../components/hosting/TriggerDeployModal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createHostedEnvVar,
  deleteHostedEnvVar,
  fetchDeployments,
  fetchHostedEnvVars,
  fetchHostedProject,
  openHostingExternalUrl,
  syncHostedProject,
  triggerProjectDeployment,
  updateHostedProject,
} from '../../services/hostingService';
import { fetchProjects } from '../../services/projectService';
import { HostingNav } from './HostingNav';
import './HostedProjectDetail.css';

export function HostedProjectDetailPage() {
  const { projectId } = useParams();
  const numericId = Number(projectId);
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [localProjects, setLocalProjects] = useState([]);
  const [deployments, setDeployments] = useState([]);
  const [envVars, setEnvVars] = useState([]);
  const [envLoaded, setEnvLoaded] = useState(false);

  const [tab, setTab] = useState('overview'); // overview | deployments | env
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [syncing, setSyncing] = useState(false);
  const [showDeployModal, setShowDeployModal] = useState(false);
  const [deploying, setDeploying] = useState(false);

  // Configuration form states
  const [localLinkId, setLocalLinkId] = useState('');
  const [repoUrl, setRepoUrl] = useState('');
  const [buildCommand, setBuildCommand] = useState('');
  const [installCommand, setInstallCommand] = useState('');
  const [outputDir, setOutputDir] = useState('');
  const [rootDir, setRootDir] = useState('');
  const [prodBranch, setProdBranch] = useState('');
  const [confirmConfigSave, setConfirmConfigSave] = useState(false);
  const [savingConfig, setSavingConfig] = useState(false);

  // Env vars form
  const [newVarName, setNewVarName] = useState('');
  const [newVarVal, setNewVarVal] = useState('');
  const [newVarEnv, setNewVarEnv] = useState('production');
  const [newVarSecret, setNewVarSecret] = useState(true);
  const [deleteVarTarget, setDeleteVarTarget] = useState(null);

  const hydrateConfigFields = (hp) => {
    const meta = hp.configuration_metadata || {};
    setLocalLinkId(hp.local_project_id ? String(hp.local_project_id) : '');
    setRepoUrl(hp.repository_url || '');
    setBuildCommand(meta.build_command || '');
    setInstallCommand(meta.install_command || '');
    setOutputDir(meta.output_directory || '');
    setRootDir(meta.root_directory || '');
    setProdBranch(hp.production_branch || '');
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchHostedProject(numericId),
      fetchDeployments({ project_id: numericId, limit: 30 }),
      fetchProjects(),
    ])
      .then(([hp, deps, localList]) => {
        if (!active) return;
        setProject(hp);
        hydrateConfigFields(hp);
        setDeployments(deps);
        setLocalProjects(localList || []);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load hosted project.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [numericId]);

  const handleSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      const updated = await syncHostedProject(numericId);
      setProject(updated);
      hydrateConfigFields(updated);
      const deps = await fetchDeployments({ project_id: numericId, limit: 30 });
      setDeployments(deps);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sync failed.');
    } finally {
      setSyncing(false);
    }
  };

  const handleLoadEnvVars = async () => {
    if (!project?.capabilities?.can_manage_env_vars) return;
    setError(null);
    try {
      const vars = await fetchHostedEnvVars(numericId);
      setEnvVars(vars);
      setEnvLoaded(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load environment variables.');
    }
  };

  const handleSaveLocalAssociation = async () => {
    setSavingConfig(true);
    setError(null);
    try {
      const updated = await updateHostedProject(numericId, {
        local_project_id: localLinkId ? Number(localLinkId) : null,
        clear_local_project: !localLinkId,
        repository_url: repoUrl.trim() || null,
      });
      setProject(updated);
      hydrateConfigFields(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update project association.');
    } finally {
      setSavingConfig(false);
    }
  };

  const handleConfirmProviderConfig = async () => {
    if (!project) return;
    setSavingConfig(true);
    setError(null);
    const editable = new Set(project.capabilities?.editable_config_fields || []);
    const patch = {};
    if (editable.has('build_command')) patch.build_command = buildCommand;
    if (editable.has('install_command')) patch.install_command = installCommand;
    if (editable.has('output_directory')) patch.output_directory = outputDir;
    if (editable.has('root_directory')) patch.root_directory = rootDir;
    if (editable.has('production_branch')) patch.production_branch = prodBranch;

    try {
      const updated = await updateHostedProject(numericId, {
        config_patch: patch,
        confirm_provider_update: true,
      });
      setProject(updated);
      hydrateConfigFields(updated);
      setConfirmConfigSave(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Provider configuration update failed.');
    } finally {
      setSavingConfig(false);
    }
  };

  const handleCreateEnvVar = async (e) => {
    e.preventDefault();
    if (!newVarName.trim()) return;
    setError(null);
    try {
      await createHostedEnvVar(numericId, {
        variable_name: newVarName.trim(),
        value: newVarVal,
        environment: newVarEnv,
        is_secret: newVarSecret,
      });
      setNewVarName('');
      setNewVarVal('');
      await handleLoadEnvVars();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create environment variable.');
    }
  };

  const handleConfirmDeleteEnvVar = async () => {
    if (!deleteVarTarget) return;
    try {
      await deleteHostedEnvVar(deleteVarTarget.id);
      setDeleteVarTarget(null);
      await handleLoadEnvVars();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete environment variable.');
    }
  };

  const handleTriggerDeploy = async (payload) => {
    setDeploying(true);
    try {
      const created = await triggerProjectDeployment(numericId, payload);
      setShowDeployModal(false);
      navigate(`/hosting/deployments/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Deployment trigger failed.');
    } finally {
      setDeploying(false);
    }
  };

  if (loading) {
    return (
      <div className="ds-hosted-detail">
        <HostingNav />
        <div className="ds-empty-state">Loading hosted project...</div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="ds-hosted-detail">
        <HostingNav />
        <div className="ds-form__error" role="alert">
          {error || 'Hosted project not found.'}
        </div>
      </div>
    );
  }

  const caps = project.capabilities || {};
  const editableFields = new Set(caps.editable_config_fields || []);

  return (
    <div className="ds-hosted-detail">
      <HostingNav
        rightSlot={
          <div className="ds-table__actions">
            <Link to="/hosting/projects">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={13} />
                <span>All Projects</span>
              </Button>
            </Link>
            <Button variant="secondary" size="sm" onClick={handleSync} disabled={syncing}>
              <RefreshCw size={13} />
              <span>{syncing ? 'Syncing...' : 'Sync'}</span>
            </Button>
            {project.production_url && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => openHostingExternalUrl(project.production_url)}
              >
                <ExternalLink size={13} />
                <span>Visit Site</span>
              </Button>
            )}
            <Button
              variant="primary"
              size="sm"
              disabled={!caps.can_trigger_deployment}
              onClick={() => setShowDeployModal(true)}
            >
              <Rocket size={13} />
              <span>Deploy</span>
            </Button>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-hosted-detail__header">
        <div>
          <h1 className="ds-page-title">{project.name}</h1>
          <div className="ds-table__actions">
            <Badge variant="muted">{project.provider}</Badge>
            {project.framework && <Badge variant="muted">{project.framework}</Badge>}
            {project.production_branch && (
              <Badge variant="muted">branch: {project.production_branch}</Badge>
            )}
          </div>
        </div>
      </div>

      <nav className="ds-tabs" aria-label="Hosted project sections">
        <button
          type="button"
          className={`ds-tab ${tab === 'overview' ? 'is-active' : ''}`}
          onClick={() => setTab('overview')}
        >
          Overview &amp; Configuration
        </button>
        <button
          type="button"
          className={`ds-tab ${tab === 'deployments' ? 'is-active' : ''}`}
          onClick={() => setTab('deployments')}
        >
          Deployments ({deployments.length})
        </button>
        <button
          type="button"
          className={`ds-tab ${tab === 'env' ? 'is-active' : ''}`}
          onClick={() => {
            setTab('env');
            if (!envLoaded && caps.can_manage_env_vars) {
              handleLoadEnvVars();
            }
          }}
        >
          Environment Variables
        </button>
      </nav>

      {tab === 'overview' && (
        <div className="ds-hosted-detail__grid">
          <Card title="Local DevStation Linkage" subtitle="Associate this hosted site with a local project or repository URL.">
            <div className="ds-form">
              <div className="ds-form__field">
                <label htmlFor="hp-local-proj">Local DevStation Project</label>
                <select
                  id="hp-local-proj"
                  className="ds-input"
                  value={localLinkId}
                  onChange={(e) => setLocalLinkId(e.target.value)}
                >
                  <option value="">None (Cloud-only)</option>
                  {localProjects.map((lp) => (
                    <option key={lp.id} value={lp.id}>
                      {lp.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="ds-form__field">
                <label htmlFor="hp-repo-url">Git Repository URL</label>
                <input
                  id="hp-repo-url"
                  type="text"
                  className="ds-input mono"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  placeholder="https://github.com/org/repo"
                />
              </div>
              <div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleSaveLocalAssociation}
                  disabled={savingConfig}
                >
                  Save Local Association
                </Button>
              </div>
            </div>
          </Card>

          <Card
            title="Provider Build & Branch Settings"
            subtitle="Only settings supported by this provider's API are editable; remote changes require confirmation."
          >
            <div className="ds-form">
              {editableFields.has('production_branch') && (
                <div className="ds-form__field">
                  <label htmlFor="hp-branch">Production Branch</label>
                  <input
                    id="hp-branch"
                    type="text"
                    className="ds-input mono"
                    value={prodBranch}
                    onChange={(e) => setProdBranch(e.target.value)}
                  />
                </div>
              )}
              {editableFields.has('build_command') && (
                <div className="ds-form__field">
                  <label htmlFor="hp-build-cmd">Build Command</label>
                  <input
                    id="hp-build-cmd"
                    type="text"
                    className="ds-input mono"
                    value={buildCommand}
                    onChange={(e) => setBuildCommand(e.target.value)}
                  />
                </div>
              )}
              {editableFields.has('install_command') && (
                <div className="ds-form__field">
                  <label htmlFor="hp-install-cmd">Install Command</label>
                  <input
                    id="hp-install-cmd"
                    type="text"
                    className="ds-input mono"
                    value={installCommand}
                    onChange={(e) => setInstallCommand(e.target.value)}
                  />
                </div>
              )}
              {editableFields.has('output_directory') && (
                <div className="ds-form__field">
                  <label htmlFor="hp-out-dir">Output Directory</label>
                  <input
                    id="hp-out-dir"
                    type="text"
                    className="ds-input mono"
                    value={outputDir}
                    onChange={(e) => setOutputDir(e.target.value)}
                  />
                </div>
              )}
              {editableFields.has('root_directory') && (
                <div className="ds-form__field">
                  <label htmlFor="hp-root-dir">Root Directory</label>
                  <input
                    id="hp-root-dir"
                    type="text"
                    className="ds-input mono"
                    value={rootDir}
                    onChange={(e) => setRootDir(e.target.value)}
                  />
                </div>
              )}

              <div>
                <Button
                  variant="primary"
                  size="sm"
                  disabled={!caps.can_edit_config || savingConfig}
                  onClick={() => setConfirmConfigSave(true)}
                >
                  Update Remote Settings
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}

      {tab === 'deployments' && (
        <Card title="Project Deployments" subtitle="Recent deployments synchronized from provider.">
          {deployments.length === 0 ? (
            <div className="ds-empty-state">No deployments recorded yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Environment</th>
                    <th>Branch / Commit</th>
                    <th>Status</th>
                    <th>Started</th>
                  </tr>
                </thead>
                <tbody>
                  {deployments.map((d) => (
                    <tr key={d.id}>
                      <td className="mono">
                        <Link to={`/hosting/deployments/${d.id}`} className="ds-table__link">
                          {d.provider_deployment_id}
                        </Link>
                      </td>
                      <td className="mono">{d.environment}</td>
                      <td className="mono">
                        {d.branch || '—'} {d.commit_reference ? `(${d.commit_reference})` : ''}
                      </td>
                      <td>
                        <DeploymentStatusBadge
                          status={d.deployment_status}
                          providerStatus={d.provider_status}
                        />
                      </td>
                      <td className="mono">
                        {d.started_at ? new Date(d.started_at).toLocaleString() : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === 'env' && (
        <Card
          title="Provider Environment Variables"
          subtitle="Secret values are masked and never persisted in DevStation tables or auto-synced from .env files."
          actions={
            caps.can_manage_env_vars && (
              <Button variant="secondary" size="sm" onClick={handleLoadEnvVars}>
                <RefreshCw size={12} />
                <span>Refresh</span>
              </Button>
            )
          }
        >
          {!caps.can_manage_env_vars ? (
            <div className="ds-empty-state">
              {caps.display_name || project.provider} does not support hosting runtime environment
              variables via REST API.
            </div>
          ) : (
            <div className="ds-form">
              <form className="ds-hosted-env-add" onSubmit={handleCreateEnvVar}>
                <input
                  type="text"
                  className="ds-input mono"
                  value={newVarName}
                  onChange={(e) => setNewVarName(e.target.value)}
                  placeholder="KEY_NAME"
                  aria-label="New variable name"
                  required
                />
                <input
                  type={newVarSecret ? 'password' : 'text'}
                  className="ds-input mono"
                  value={newVarVal}
                  onChange={(e) => setNewVarVal(e.target.value)}
                  placeholder="Value"
                  aria-label="New variable value"
                />
                <select
                  className="ds-input"
                  value={newVarEnv}
                  onChange={(e) => setNewVarEnv(e.target.value)}
                  aria-label="Variable target environment"
                >
                  {(caps.supported_environments || ['production']).map((ev) => (
                    <option key={ev} value={ev}>
                      {ev}
                    </option>
                  ))}
                </select>
                <label className="ds-checkbox">
                  <input
                    type="checkbox"
                    checked={newVarSecret}
                    onChange={(e) => setNewVarSecret(e.target.checked)}
                  />
                  <span>Secret</span>
                </label>
                <Button type="submit" variant="secondary" size="sm">
                  <Plus size={12} />
                  <span>Add</span>
                </Button>
              </form>

              {envVars.length === 0 ? (
                <div className="ds-empty-state">No environment variables configured.</div>
              ) : (
                <div className="ds-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Environment</th>
                        <th>Value</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {envVars.map((v) => (
                        <tr key={v.id || `${v.variable_name}-${v.environment}`}>
                          <td className="mono">{v.variable_name}</td>
                          <td className="mono">{v.environment}</td>
                          <td className="mono">
                            {v.is_secret ? '••••••••' : v.masked_value || '—'}
                          </td>
                          <td>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => setDeleteVarTarget(v)}
                              aria-label={`Delete ${v.variable_name}`}
                            >
                              <Trash2 size={12} />
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </Card>
      )}

      {showDeployModal && (
        <TriggerDeployModal
          open
          project={project}
          busy={deploying}
          onConfirm={handleTriggerDeploy}
          onCancel={() => setShowDeployModal(false)}
        />
      )}

      <ConfirmDialog
        open={confirmConfigSave}
        title="Confirm Remote Configuration Update"
        message={`Push updated build/branch settings to ${project.provider} for "${project.name}"?`}
        confirmLabel="Update Remote Settings"
        busy={savingConfig}
        onConfirm={handleConfirmProviderConfig}
        onCancel={() => setConfirmConfigSave(false)}
      />

      <ConfirmDialog
        open={Boolean(deleteVarTarget)}
        title="Delete Remote Environment Variable"
        message={
          deleteVarTarget
            ? `Delete "${deleteVarTarget.variable_name}" (${deleteVarTarget.environment}) from ${project.provider}?`
            : ''
        }
        confirmLabel="Delete Variable"
        onConfirm={handleConfirmDeleteEnvVar}
        onCancel={() => setDeleteVarTarget(null)}
      />
    </div>
  );
}
