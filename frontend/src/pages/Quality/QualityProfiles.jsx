import { AlertTriangle, Play, Plus, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  createQualityProfile,
  deleteQualityProfile,
  listQualityProfiles,
  runQualityProfile,
  statusBadgeVariant,
} from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function QualityProfilesPage() {
  const [projects, setProjects] = useState([]);
  const [profiles, setProfiles] = useState([]);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [projectId, setProjectId] = useState('');
  const [testFramework, setTestFramework] = useState('pytest');
  const [lintTool, setLintTool] = useState('');
  const [formatTool, setFormatTool] = useState('');
  const [typecheckTool, setTypecheckTool] = useState('');

  const [lastExecution, setLastExecution] = useState(null);
  const [confirmProfile, setConfirmProfile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get('/projects'), listQualityProfiles()])
      .then(([projRes, profRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        const safeP = Array.isArray(plist) ? plist : [];
        setProjects(safeP);
        if (safeP.length > 0) setProjectId(String(safeP[0].id));
        setProfiles(Array.isArray(profRes) ? profRes : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load profiles.');
      });
    return () => {
      active = false;
    };
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await createQualityProfile({
        name: name.trim(),
        description: description.trim() || null,
        project_id: projectId ? Number(projectId) : null,
        configuration: {
          test_framework: testFramework.trim() || null,
          lint_tool: lintTool.trim() || null,
          format_tool: formatTool.trim() || null,
          typecheck_tool: typecheckTool.trim() || null,
          steps_order: ['test', 'lint', 'format_check', 'typecheck'],
          timeout_seconds: 180,
        },
      });
      setName('');
      setDescription('');
      const updated = await listQualityProfiles();
      setProfiles(Array.isArray(updated) ? updated : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create quality profile.');
    } finally {
      setBusy(false);
    }
  };

  const handleRun = async (profile, confirmCustom = false) => {
    if (profile.configuration?.test_command && !confirmCustom) {
      setConfirmProfile(profile);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const execRes = await runQualityProfile(profile.id, {
        project_id: profile.project_id || (projectId ? Number(projectId) : undefined),
        confirm_custom_command: confirmCustom,
      });
      setLastExecution(execRes);
      setConfirmProfile(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Profile execution failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await deleteQualityProfile(id);
      const updated = await listQualityProfiles();
      setProfiles(Array.isArray(updated) ? updated : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete profile.');
    }
  };

  return (
    <div className="ds-quality-page">
      <QualityNav />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Create Quality Profile"
        subtitle="Combine project-validated test, lint, format-check, and type-check steps into reusable suites."
      >
        <form onSubmit={handleCreate} className="ds-quality-toolbar">
          <input
            type="text"
            className="ds-input"
            aria-label="Profile name"
            placeholder="Profile name (e.g. Python CI Gate)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <select
            aria-label="Profile project"
            className="ds-input"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            <option value="">Unassigned (choose at run)</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <input
            type="text"
            className="ds-input"
            placeholder="Test tool (pytest, vitest...)"
            value={testFramework}
            onChange={(e) => setTestFramework(e.target.value)}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Lint tool (eslint, ruff...)"
            value={lintTool}
            onChange={(e) => setLintTool(e.target.value)}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Format tool (prettier, black...)"
            value={formatTool}
            onChange={(e) => setFormatTool(e.target.value)}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Type tool (tsc, mypy...)"
            value={typecheckTool}
            onChange={(e) => setTypecheckTool(e.target.value)}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Button variant="primary" size="sm" type="submit" disabled={busy}>
            <Plus size={13} />
            <span>Create Profile</span>
          </Button>
        </form>
      </Card>

      {lastExecution && (
        <Card
          title={`Profile Execution #${lastExecution.id} (${lastExecution.tool_name})`}
          subtitle={`Duration: ${lastExecution.duration ?? 0}s • ${lastExecution.error_count} errors`}
          action={<Badge variant={statusBadgeVariant(lastExecution.status)}>{lastExecution.status}</Badge>}
        >
          <pre className="ds-quality-output">{JSON.stringify(lastExecution.summary, null, 2)}</pre>
        </Card>
      )}

      <Card title="Saved Quality Profiles" subtitle="Profiles never auto-execute when registered.">
        {profiles.length === 0 ? (
          <div className="ds-empty-state">No quality profiles created yet.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Project</th>
                  <th>Configured Checks</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {profiles.map((prof) => {
                  const cfg = prof.configuration || {};
                  const summary = [
                    cfg.test_framework && `test:${cfg.test_framework}`,
                    cfg.lint_tool && `lint:${cfg.lint_tool}`,
                    cfg.format_tool && `fmt:${cfg.format_tool}`,
                    cfg.typecheck_tool && `types:${cfg.typecheck_tool}`,
                  ]
                    .filter(Boolean)
                    .join(' • ');

                  return (
                    <tr key={prof.id}>
                      <td>
                        <strong>{prof.name}</strong>
                        {prof.description && (
                          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                            {prof.description}
                          </div>
                        )}
                      </td>
                      <td>{prof.project_name || 'Any Project'}</td>
                      <td className="mono" style={{ fontSize: '12px' }}>{summary || 'None configured'}</td>
                      <td>
                        <div className="ds-table__actions">
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={busy}
                            onClick={() => handleRun(prof, false)}
                          >
                            <Play size={12} />
                            <span>Run Profile</span>
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            aria-label={`Delete profile ${prof.name}`}
                            onClick={() => handleDelete(prof.id)}
                          >
                            <Trash2 size={12} />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(confirmProfile)}
        title="Confirm Profile Execution"
        message={`Profile '${confirmProfile?.name || ''}' contains custom command '${confirmProfile?.configuration?.test_command || ''}'. Run it now?`}
        confirmLabel="Run Profile"
        busy={busy}
        onConfirm={() => handleRun(confirmProfile, true)}
        onCancel={() => setConfirmProfile(null)}
      />
    </div>
  );
}
