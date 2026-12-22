import { AlertTriangle, Code, Play, ShieldAlert } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  checkProjectFormatting,
  getProjectTools,
  listProjectFindings,
  openProjectInEditor,
  runProjectFormatting,
  runProjectLint,
  runProjectTypeCheck,
  statusBadgeVariant,
} from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function AnalysisWorkspacePage() {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [tools, setTools] = useState([]);
  const [findings, setFindings] = useState([]);
  const [severityFilter, setSeverityFilter] = useState('');
  const [toolFilter, setToolFilter] = useState('');
  const [searchText, setSearchText] = useState('');
  const [formatResult, setFormatResult] = useState(null);
  const [confirmFormatOpen, setConfirmFormatOpen] = useState(false);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get('/projects')
      .then((res) => {
        if (!active) return;
        const list = res.data?.projects || res.data || [];
        const safe = Array.isArray(list) ? list : [];
        setProjects(safe);
        if (safe.length > 0) setProjectId(String(safe[0].id));
      })
      .catch(() => {
        if (active) setProjects([]);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!projectId) return undefined;
    let active = true;
    const pid = Number(projectId);
    Promise.all([getProjectTools(pid), listProjectFindings(pid)])
      .then(([toolsRes, findRes]) => {
        if (!active) return;
        setTools(toolsRes.tools || []);
        setFindings(Array.isArray(findRes) ? findRes : []);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load analysis findings.');
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const reloadFindings = async (sev = severityFilter, tool = toolFilter, search = searchText) => {
    if (!projectId) return;
    try {
      const list = await listProjectFindings(Number(projectId), {
        severity: sev || undefined,
        tool_name: tool || undefined,
        search: search || undefined,
      });
      setFindings(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to filter findings.');
    }
  };

  const handleRunLint = async (toolId = null) => {
    if (!projectId) return;
    setBusy('lint');
    setError(null);
    try {
      await runProjectLint(Number(projectId), { tool_id: toolId || undefined });
      await reloadFindings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lint run failed.');
    } finally {
      setBusy(null);
    }
  };

  const handleRunTypeCheck = async (toolId = null) => {
    if (!projectId) return;
    setBusy('types');
    setError(null);
    try {
      await runProjectTypeCheck(Number(projectId), { tool_id: toolId || undefined });
      await reloadFindings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Type check failed.');
    } finally {
      setBusy(null);
    }
  };

  const handleCheckFormat = async () => {
    if (!projectId) return;
    setBusy('fmt-check');
    setError(null);
    try {
      const res = await checkProjectFormatting(Number(projectId), {});
      setFormatResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Format check failed.');
    } finally {
      setBusy(null);
    }
  };

  const handleApplyFormat = async () => {
    if (!projectId) return;
    setBusy('fmt-write');
    setError(null);
    try {
      const res = await runProjectFormatting(Number(projectId), { confirm_format: true });
      setFormatResult(res);
      setConfirmFormatOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Formatting failed.');
    } finally {
      setBusy(null);
    }
  };

  const handleOpenEditor = async () => {
    if (!projectId) return;
    try {
      await openProjectInEditor(Number(projectId));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No configured editor could be launched.');
    }
  };

  const linters = tools.filter((t) => t.category === 'linting' && t.installed);
  const typeCheckers = tools.filter((t) => t.category === 'typechecking' && t.installed);

  return (
    <div className="ds-quality-page">
      <QualityNav
        rightSlot={
          <div className="ds-quality-toolbar">
            <select
              aria-label="Analysis project"
              className="ds-input"
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <Button variant="secondary" size="sm" onClick={handleOpenEditor} disabled={!projectId}>
              <Code size={13} />
              <span>Open in Editor</span>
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

      <Card
        title="Static Analysis, Type Checking & Formatting"
        subtitle="Linting and type-checking never auto-modify files; formatting writes require confirmation."
      >
        <div className="ds-quality-toolbar">
          <Button variant="primary" size="sm" onClick={() => handleRunLint(linters[0]?.tool_id)} disabled={!projectId || Boolean(busy)}>
            <Play size={13} />
            <span>{busy === 'lint' ? 'Running Linter...' : 'Run Linter'}</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleRunTypeCheck(typeCheckers[0]?.tool_id)} disabled={!projectId || Boolean(busy)}>
            <Play size={13} />
            <span>{busy === 'types' ? 'Running Type Check...' : 'Run Type Check'}</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={handleCheckFormat} disabled={!projectId || Boolean(busy)}>
            <span>{busy === 'fmt-check' ? 'Checking...' : 'Check Formatting'}</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setConfirmFormatOpen(true)} disabled={!projectId || Boolean(busy)}>
            <ShieldAlert size={13} />
            <span>Format Project...</span>
          </Button>
        </div>
      </Card>

      {formatResult && (
        <Card
          title={`Formatter (${formatResult.tool_name})`}
          subtitle={`Mode: ${formatResult.mode} • Duration: ${formatResult.duration}s`}
          action={<Badge variant={statusBadgeVariant(formatResult.status)}>{formatResult.status}</Badge>}
        >
          <pre className="ds-quality-output">{formatResult.preview_diff || 'All checked files conform to formatter style.'}</pre>
        </Card>
      )}

      <Card
        title="Normalized Lint & Type Findings"
        subtitle={`${findings.length} finding${findings.length === 1 ? '' : 's'} recorded.`}
        action={
          <div className="ds-quality-toolbar">
            <input
              type="text"
              className="ds-input"
              placeholder="Search rule or message..."
              value={searchText}
              onChange={(e) => {
                setSearchText(e.target.value);
                reloadFindings(severityFilter, toolFilter, e.target.value);
              }}
            />
            <select
              aria-label="Filter by severity"
              className="ds-input"
              value={severityFilter}
              onChange={(e) => {
                setSeverityFilter(e.target.value);
                reloadFindings(e.target.value, toolFilter, searchText);
              }}
            >
              <option value="">All Severities</option>
              <option value="Error">Error</option>
              <option value="Warning">Warning</option>
              <option value="Information">Information</option>
            </select>
            <input
              type="text"
              className="ds-input"
              placeholder="Filter tool (eslint, tsc...)"
              value={toolFilter}
              onChange={(e) => {
                setToolFilter(e.target.value);
                reloadFindings(severityFilter, e.target.value, searchText);
              }}
            />
          </div>
        }
      >
        {findings.length === 0 ? (
          <div className="ds-empty-state">No findings recorded for the active project and filters.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Kind</th>
                  <th>Tool</th>
                  <th>Severity</th>
                  <th>Rule</th>
                  <th>Location</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {findings.map((f) => (
                  <tr key={f.id}>
                    <td className="mono">{f.check_kind}</td>
                    <td className="mono">{f.tool_name}</td>
                    <td><Badge variant={statusBadgeVariant(f.severity)}>{f.severity}</Badge></td>
                    <td className="mono">{f.rule_id || '—'}</td>
                    <td className="mono" style={{ fontSize: '12px' }}>
                      {f.file_path || '—'}
                      {f.line_number ? `:${f.line_number}` : ''}
                      {f.column_number ? `:${f.column_number}` : ''}
                    </td>
                    <td>
                      <div>{f.message}</div>
                      {f.suggestion && (
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          Suggestion: {f.suggestion}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={confirmFormatOpen}
        title="Confirm Formatting Changes"
        message="This will rewrite matching files inside the registered project directory using the project's configured formatter. Proceed?"
        confirmLabel="Format Files"
        busy={busy === 'fmt-write'}
        onConfirm={handleApplyFormat}
        onCancel={() => setConfirmFormatOpen(false)}
      />
    </div>
  );
}
