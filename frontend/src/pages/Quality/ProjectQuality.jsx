import { AlertTriangle, Play, RefreshCw, ShieldAlert } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  checkProjectFormatting,
  getProjectCoverage,
  getProjectQualitySummary,
  getProjectTools,
  listTestRuns,
  runProjectCoverage,
  runProjectFormatting,
  runProjectLint,
  runProjectTests,
  runProjectTypeCheck,
  scanProjectTools,
  statusBadgeVariant,
} from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function ProjectQualityPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [selectedId, setSelectedId] = useState(projectId ? Number(projectId) : null);
  const [summary, setSummary] = useState(null);
  const [toolsData, setToolsData] = useState(null);
  const [coverage, setCoverage] = useState(null);
  const [runs, setRuns] = useState([]);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [formatResult, setFormatResult] = useState(null);
  const [confirmFormatModal, setConfirmFormatModal] = useState(false);
  const [busyAction, setBusyAction] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get('/projects')
      .then((res) => {
        if (!active) return;
        const list = res.data?.projects || res.data || [];
        setProjects(Array.isArray(list) ? list : []);
        if (!projectId && Array.isArray(list) && list.length > 0) {
          setSelectedId(list[0].id);
        }
      })
      .catch(() => {
        if (active) setProjects([]);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const effectiveId = projectId ? Number(projectId) : selectedId;

  useEffect(() => {
    if (!effectiveId) {
      return undefined;
    }
    let active = true;
    Promise.all([
      getProjectQualitySummary(effectiveId),
      getProjectTools(effectiveId),
      getProjectCoverage(effectiveId),
      listTestRuns({ project_id: effectiveId, limit: 10 }),
    ])
      .then(([sumRes, toolsRes, covRes, runRes]) => {
        if (!active) return;
        setSummary(sumRes);
        setToolsData(toolsRes);
        setCoverage(covRes);
        setRuns(Array.isArray(runRes) ? runRes : []);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load project quality details.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [effectiveId]);

  const refreshProjectData = async (pid = effectiveId) => {
    if (!pid) return;
    setLoading(true);
    try {
      const [sumRes, toolsRes, covRes, runRes] = await Promise.all([
        getProjectQualitySummary(pid),
        getProjectTools(pid),
        getProjectCoverage(pid),
        listTestRuns({ project_id: pid, limit: 10 }),
      ]);
      setSummary(sumRes);
      setToolsData(toolsRes);
      setCoverage(covRes);
      setRuns(Array.isArray(runRes) ? runRes : []);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Refresh failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleScanTools = async () => {
    if (!effectiveId) return;
    setBusyAction('scan');
    setError(null);
    try {
      const res = await scanProjectTools(effectiveId);
      setToolsData(res);
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tool scan failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunQuickTests = async (framework = null) => {
    if (!effectiveId) return;
    setBusyAction('tests');
    setError(null);
    try {
      await runProjectTests(effectiveId, { framework: framework || undefined });
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Test execution failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunCoverage = async () => {
    if (!effectiveId) return;
    setBusyAction('coverage');
    setError(null);
    try {
      const cov = await runProjectCoverage(effectiveId, {});
      setCoverage(cov);
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Coverage analysis failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunLint = async () => {
    if (!effectiveId) return;
    setBusyAction('lint');
    setError(null);
    try {
      const res = await runProjectLint(effectiveId, {});
      setAnalysisResult(res);
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lint check failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunTypeCheck = async () => {
    if (!effectiveId) return;
    setBusyAction('typecheck');
    setError(null);
    try {
      const res = await runProjectTypeCheck(effectiveId, {});
      setAnalysisResult(res);
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Type check failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleCheckFormatting = async () => {
    if (!effectiveId) return;
    setBusyAction('format-check');
    setError(null);
    try {
      const res = await checkProjectFormatting(effectiveId, {});
      setFormatResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Formatting check failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleConfirmFormat = async () => {
    if (!effectiveId) return;
    setBusyAction('format-write');
    setError(null);
    try {
      const res = await runProjectFormatting(effectiveId, { confirm_format: true });
      setFormatResult(res);
      setConfirmFormatModal(false);
      await refreshProjectData(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Formatting execution failed.');
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="ds-quality-page">
      <QualityNav
        rightSlot={
          <div className="ds-quality-toolbar">
            {projects.length > 0 && (
              <select
                aria-label="Select project"
                className="ds-input"
                value={effectiveId || ''}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedId(id);
                  navigate(`/quality/projects/${id}`);
                }}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={handleScanTools}
              disabled={!effectiveId || busyAction === 'scan'}
            >
              <RefreshCw size={13} />
              <span>{busyAction === 'scan' ? 'Scanning...' : 'Scan Tools'}</span>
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

      {!effectiveId ? (
        <Card title="Project Quality Workspace">
          <div className="ds-empty-state">
            No registered DevStation projects found. Register a project first under Projects.
          </div>
        </Card>
      ) : loading && !summary ? (
        <Card title="Project Quality Workspace">
          <div className="ds-empty-state">Loading project quality workspace...</div>
        </Card>
      ) : (
        <>
          {summary && (
            <div className="ds-quality-stats">
              <div className="ds-quality-stat">
                <span className="ds-quality-stat__label">Quality Status</span>
                <div>
                  <Badge variant={statusBadgeVariant(summary.quality_status)}>
                    {summary.quality_status}
                  </Badge>
                </div>
              </div>
              <div className="ds-quality-stat">
                <span className="ds-quality-stat__label">Detected Tools</span>
                <span className="ds-quality-stat__value">
                  {toolsData ? `${toolsData.installed_count} / ${toolsData.installed_count + toolsData.missing_count}` : summary.installed_tools_count}
                </span>
              </div>
              <div className="ds-quality-stat">
                <span className="ds-quality-stat__label">Coverage</span>
                <span className="ds-quality-stat__value">
                  {coverage?.has_report && coverage.line_coverage !== null
                    ? `${coverage.line_coverage}%`
                    : 'Unavailable'}
                </span>
              </div>
              <div className="ds-quality-stat">
                <span className="ds-quality-stat__label">Lint Findings</span>
                <span className="ds-quality-stat__value">
                  {summary.lint_errors} err / {summary.lint_warnings} warn
                </span>
              </div>
              <div className="ds-quality-stat">
                <span className="ds-quality-stat__label">Type Errors</span>
                <span className="ds-quality-stat__value">{summary.type_errors}</span>
              </div>
            </div>
          )}

          <Card
            title="Quality Actions"
            subtitle={summary ? `${summary.project_name} (${summary.project_path})` : ''}
          >
            <div className="ds-quality-toolbar">
              <Button
                variant="primary"
                size="sm"
                onClick={() => handleRunQuickTests()}
                disabled={Boolean(busyAction)}
              >
                <Play size={13} />
                <span>{busyAction === 'tests' ? 'Running Tests...' : 'Run Tests'}</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRunCoverage}
                disabled={Boolean(busyAction)}
              >
                <span>{busyAction === 'coverage' ? 'Measuring...' : 'Run Coverage'}</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRunLint}
                disabled={Boolean(busyAction)}
              >
                <span>{busyAction === 'lint' ? 'Linting...' : 'Run Linter'}</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRunTypeCheck}
                disabled={Boolean(busyAction)}
              >
                <span>{busyAction === 'typecheck' ? 'Checking Types...' : 'Run Type Check'}</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleCheckFormatting}
                disabled={Boolean(busyAction)}
              >
                <span>{busyAction === 'format-check' ? 'Checking...' : 'Check Formatting'}</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setConfirmFormatModal(true)}
                disabled={Boolean(busyAction)}
              >
                <ShieldAlert size={13} />
                <span>Format Files...</span>
              </Button>
            </div>
          </Card>

          {analysisResult && (
            <Card
              title={`${analysisResult.check_kind === 'typecheck' ? 'Type Check' : 'Lint'} Result (${analysisResult.tool_name})`}
              subtitle={`${analysisResult.error_count} errors, ${analysisResult.warning_count} warnings in ${analysisResult.duration}s`}
              action={
                <Badge variant={statusBadgeVariant(analysisResult.status)}>
                  {analysisResult.status}
                </Badge>
              }
            >
              {analysisResult.findings.length === 0 ? (
                <pre className="ds-quality-output">
                  {analysisResult.raw_output || 'No findings reported.'}
                </pre>
              ) : (
                <div className="ds-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Severity</th>
                        <th>Rule</th>
                        <th>Location</th>
                        <th>Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analysisResult.findings.slice(0, 50).map((f) => (
                        <tr key={f.id}>
                          <td><Badge variant={statusBadgeVariant(f.severity)}>{f.severity}</Badge></td>
                          <td className="mono">{f.rule_id || '—'}</td>
                          <td className="mono" style={{ fontSize: '12px' }}>
                            {f.file_path || '—'}{f.line_number ? `:${f.line_number}` : ''}
                          </td>
                          <td>{f.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}

          {formatResult && (
            <Card
              title={`Formatter (${formatResult.tool_name} - ${formatResult.mode})`}
              subtitle={`Duration: ${formatResult.duration}s`}
              action={<Badge variant={statusBadgeVariant(formatResult.status)}>{formatResult.status}</Badge>}
            >
              {formatResult.changed_files.length > 0 && (
                <div style={{ marginBottom: 8, fontSize: '12px' }}>
                  Changed/Unformatted files: <span className="mono">{formatResult.changed_files.join(', ')}</span>
                </div>
              )}
              <pre className="ds-quality-output">{formatResult.preview_diff || 'Clean — no formatting differences.'}</pre>
            </Card>
          )}

          <Card
            title="Detected Project Tools"
            subtitle="Read-only discovery; tools are only marked installed when their executable responds."
          >
            {!toolsData || toolsData.tools.length === 0 ? (
              <div className="ds-empty-state">No ecosystem tool configurations or executables detected yet.</div>
            ) : (
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Tool</th>
                      <th>Ecosystem</th>
                      <th>Category</th>
                      <th>Status</th>
                      <th>Version</th>
                      <th>Executable / Diagnostic</th>
                    </tr>
                  </thead>
                  <tbody>
                    {toolsData.tools.map((tool) => (
                      <tr key={`${tool.ecosystem}-${tool.tool_id}`}>
                        <td><strong>{tool.name}</strong></td>
                        <td>{tool.ecosystem}</td>
                        <td>{tool.category}</td>
                        <td>
                          <Badge variant={tool.installed ? 'success' : 'neutral'}>
                            {tool.installed ? `Installed (${tool.scope})` : 'Missing'}
                          </Badge>
                        </td>
                        <td className="mono" style={{ fontSize: '12px' }}>{tool.version || '—'}</td>
                        <td className="mono" style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                          {tool.installed ? tool.executable_path : (tool.diagnostic || 'Not found')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card title="Recent Project Test Runs">
            {runs.length === 0 ? (
              <div className="ds-empty-state">No tests have been executed for this project yet.</div>
            ) : (
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Run</th>
                      <th>Framework</th>
                      <th>Status</th>
                      <th>Passed / Failed / Total</th>
                      <th>Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <Link to={`/quality/tests/${r.id}`} className="ds-link mono">#{r.id}</Link>
                        </td>
                        <td className="mono">{r.framework}</td>
                        <td><Badge variant={statusBadgeVariant(r.status)}>{r.status}</Badge></td>
                        <td className="mono">
                          {r.parsed_available
                            ? `${r.passed_tests ?? 0} / ${r.failed_tests ?? 0} / ${r.total_tests ?? 0}`
                            : 'Raw output only'}
                        </td>
                        <td className="mono">{r.duration !== null ? `${r.duration}s` : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}

      <ConfirmDialog
        open={confirmFormatModal}
        title="Confirm Code Formatting"
        message="Formatting will modify source files inside the selected project directory. Check formatting first if you want a read-only preview before writing changes."
        confirmLabel={busyAction === 'format-write' ? 'Formatting...' : 'Apply Formatting'}
        busy={busyAction === 'format-write'}
        onConfirm={handleConfirmFormat}
        onCancel={() => setConfirmFormatModal(false)}
      />
    </div>
  );
}
