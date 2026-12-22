import { AlertTriangle, Play, RotateCw, Square, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient, resolveApiBaseUrl } from '../../services/apiClient';
import {
  cancelTestRun,
  clearTestHistory,
  deleteTestRun,
  getProjectTools,
  getTestRun,
  listTestRuns,
  rerunTestRun,
  runProjectTests,
  statusBadgeVariant,
} from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function TestsWorkspacePage() {
  const { runId } = useParams();

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [tools, setTools] = useState([]);
  const [framework, setFramework] = useState('');
  const [targetPath, setTargetPath] = useState('');
  const [testSelector, setTestSelector] = useState('');
  const [customCommand, setCustomCommand] = useState('');
  const [confirmCustomOpen, setConfirmCustomOpen] = useState(false);

  const [activeRun, setActiveRun] = useState(null);
  const [liveLines, setLiveLines] = useState([]);
  const [runs, setRuns] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [searchText, setSearchText] = useState('');
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiClient.get('/projects'),
      listTestRuns({ limit: 50 }),
    ])
      .then(([projRes, runsRes]) => {
        if (!active) return;
        const list = projRes.data?.projects || projRes.data || [];
        const safeProjects = Array.isArray(list) ? list : [];
        setProjects(safeProjects);
        if (safeProjects.length > 0) {
          setSelectedProjectId(String(safeProjects[0].id));
        }
        setRuns(Array.isArray(runsRes) ? runsRes : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load test workspace.');
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedProjectId) return undefined;
    let active = true;
    getProjectTools(Number(selectedProjectId))
      .then((res) => {
        if (!active) return;
        const testTools = (res.tools || []).filter((t) => t.category === 'testing' && t.installed);
        setTools(testTools);
        setFramework(testTools[0]?.tool_id || '');
      })
      .catch(() => {
        if (active) setTools([]);
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  useEffect(() => {
    if (!runId) return undefined;
    let active = true;
    getTestRun(Number(runId))
      .then((res) => {
        if (!active) return;
        setActiveRun(res);
        setLiveLines([]);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load test run details.');
      });
    return () => {
      active = false;
    };
  }, [runId]);

  // Connect to /ws/v1/events when running async to stream real-time stdout/stderr lines
  useEffect(() => {
    if (!activeRun || !['Queued', 'Running'].includes(activeRun.status)) {
      return undefined;
    }
    const baseHttp = resolveApiBaseUrl().replace(/\/api\/v1$/, '');
    const wsUrl = baseHttp.replace(/^http/, 'ws') + '/ws/v1/events';
    let socket = null;
    try {
      socket = new WebSocket(wsUrl);
      socket.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.run_id !== activeRun.id) return;
          if (msg.type === 'quality.run_output') {
            setLiveLines((prev) => [...prev.slice(-499), msg.line]);
          } else if (msg.type === 'quality.run_completed' || msg.type === 'quality.run_canceled') {
            getTestRun(activeRun.id).then((updated) => {
              setActiveRun(updated);
              setRunning(false);
            });
            listTestRuns({ limit: 50 }).then((list) => setRuns(Array.isArray(list) ? list : []));
          }
        } catch {
          // ignore malformed event payload
        }
      };
    } catch {
      // Fallback polling remains active below if WebSocket unavailable
    }

    const timer = window.setInterval(() => {
      getTestRun(activeRun.id)
        .then((updated) => {
          setActiveRun(updated);
          if (!['Queued', 'Running'].includes(updated.status)) {
            setRunning(false);
            listTestRuns({ limit: 50 }).then((list) => setRuns(Array.isArray(list) ? list : []));
          }
        })
        .catch(() => {});
    }, 1500);

    return () => {
      window.clearInterval(timer);
      if (socket) {
        try {
          socket.close();
        } catch {
          // ignore close error
        }
      }
    };
  }, [activeRun]);

  const reloadHistory = async (nextStatus = statusFilter, nextSearch = searchText) => {
    try {
      const list = await listTestRuns({
        status: nextStatus || undefined,
        search: nextSearch || undefined,
        limit: 50,
      });
      setRuns(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load history.');
    }
  };

  const executeTests = async (confirmCustom = false) => {
    if (!selectedProjectId) return;
    if (customCommand.trim() && !confirmCustom) {
      setConfirmCustomOpen(true);
      return;
    }
    setRunning(true);
    setLiveLines([]);
    setError(null);
    try {
      const res = await runProjectTests(Number(selectedProjectId), {
        framework: framework || undefined,
        target_path: targetPath.trim() || undefined,
        test_selector: testSelector.trim() || undefined,
        custom_command: customCommand.trim() || undefined,
        confirm_custom_command: confirmCustom,
      });
      setActiveRun(res);
      setConfirmCustomOpen(false);
      await reloadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to execute tests.');
    } finally {
      setRunning(false);
    }
  };

  const handleCancel = async () => {
    if (!activeRun) return;
    try {
      const res = await cancelTestRun(activeRun.id);
      setActiveRun(res);
      setRunning(false);
      await reloadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cancel failed.');
    }
  };

  const handleRerun = async (id) => {
    setRunning(true);
    setError(null);
    try {
      const res = await rerunTestRun(id, false);
      setActiveRun(res);
      await reloadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Re-run failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleDeleteRun = async (id) => {
    try {
      await deleteTestRun(id);
      if (activeRun?.id === id) setActiveRun(null);
      await reloadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete test run.');
    }
  };

  const handleClearHistory = async () => {
    try {
      await clearTestHistory();
      setConfirmClearOpen(false);
      setRuns([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to clear test history.');
    }
  };

  const displayOutput =
    liveLines.length > 0
      ? liveLines.join('\n')
      : [activeRun?.stdout_excerpt, activeRun?.stderr_excerpt].filter(Boolean).join('\n\n');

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
        title="Test Execution Workspace"
        subtitle="Executes project tests via argument arrays inside registered directories."
      >
        <div className="ds-quality-toolbar">
          <select
            aria-label="Test project"
            className="ds-input"
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
          >
            <option value="">Select project...</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>

          <select
            aria-label="Test framework"
            className="ds-input"
            value={framework}
            onChange={(e) => setFramework(e.target.value)}
          >
            {tools.length === 0 ? (
              <option value="">No installed test runner</option>
            ) : (
              tools.map((t) => (
                <option key={t.tool_id} value={t.tool_id}>
                  {t.name} ({t.scope})
                </option>
              ))
            )}
          </select>

          <input
            type="text"
            className="ds-input"
            placeholder="Target file or dir (optional)"
            value={targetPath}
            onChange={(e) => setTargetPath(e.target.value)}
          />

          <input
            type="text"
            className="ds-input"
            placeholder="Test selector / -k filter"
            value={testSelector}
            onChange={(e) => setTestSelector(e.target.value)}
          />

          <input
            type="text"
            className="ds-input"
            placeholder="Custom command (confirm required)"
            value={customCommand}
            onChange={(e) => setCustomCommand(e.target.value)}
          />

          <Button
            variant="primary"
            size="sm"
            disabled={!selectedProjectId || running}
            onClick={() => executeTests(false)}
          >
            <Play size={13} />
            <span>{running ? 'Running...' : 'Run Tests'}</span>
          </Button>

          {activeRun && ['Queued', 'Running'].includes(activeRun.status) && (
            <Button variant="secondary" size="sm" onClick={handleCancel}>
              <Square size={13} />
              <span>Cancel</span>
            </Button>
          )}
        </div>
      </Card>

      {activeRun && (
        <Card
          title={`Test Run #${activeRun.id} (${activeRun.framework})`}
          subtitle={`Command: ${activeRun.command}`}
          action={
            <div className="ds-table__actions">
              <Badge variant={statusBadgeVariant(activeRun.status)}>{activeRun.status}</Badge>
              <Button variant="secondary" size="sm" onClick={() => handleRerun(activeRun.id)}>
                <RotateCw size={12} />
                <span>Re-run</span>
              </Button>
            </div>
          }
        >
          <div className="ds-quality-stats" style={{ marginBottom: 16 }}>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Total</span>
              <span className="ds-quality-stat__value">
                {activeRun.parsed_available ? activeRun.total_tests ?? 0 : 'Unavailable'}
              </span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Passed</span>
              <span className="ds-quality-stat__value">
                {activeRun.parsed_available ? activeRun.passed_tests ?? 0 : '—'}
              </span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Failed</span>
              <span className="ds-quality-stat__value">
                {activeRun.parsed_available ? activeRun.failed_tests ?? 0 : '—'}
              </span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Skipped</span>
              <span className="ds-quality-stat__value">
                {activeRun.parsed_available ? activeRun.skipped_tests ?? 0 : '—'}
              </span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Exit / Duration</span>
              <span className="ds-quality-stat__value mono">
                {activeRun.exit_code ?? '—'} • {activeRun.duration !== null ? `${activeRun.duration}s` : '—'}
              </span>
            </div>
          </div>

          {activeRun.findings && activeRun.findings.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <h3 style={{ fontSize: '13px', marginBottom: 8 }}>Failed Tests ({activeRun.findings.length})</h3>
              {activeRun.findings.map((f) => (
                <div key={f.id} style={{ marginBottom: 10 }}>
                  <div>
                    <strong className="mono">{f.test_name}</strong>
                    {f.file_path && (
                      <span className="mono" style={{ marginLeft: 8, fontSize: '12px', color: 'var(--text-muted)' }}>
                        {f.file_path}{f.line_number ? `:${f.line_number}` : ''}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>{f.message}</div>
                  {f.stack_trace && <pre className="ds-quality-finding-stack">{f.stack_trace}</pre>}
                </div>
              ))}
            </div>
          )}

          <pre className="ds-quality-output">{displayOutput || 'No terminal output captured.'}</pre>
        </Card>
      )}

      <Card
        title="Test Execution History"
        subtitle="Persisted runs with bounded log excerpts."
        action={
          <div className="ds-quality-toolbar">
            <input
              type="text"
              className="ds-input"
              placeholder="Search history..."
              value={searchText}
              onChange={(e) => {
                setSearchText(e.target.value);
                reloadHistory(statusFilter, e.target.value);
              }}
            />
            <select
              aria-label="Filter test history by status"
              className="ds-input"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                reloadHistory(e.target.value, searchText);
              }}
            >
              <option value="">All Statuses</option>
              <option value="Passed">Passed</option>
              <option value="Failed">Failed</option>
              <option value="Canceled">Canceled</option>
              <option value="Error">Error</option>
              <option value="Unknown">Unknown</option>
            </select>
            {runs.length > 0 && (
              <Button variant="secondary" size="sm" onClick={() => setConfirmClearOpen(true)}>
                <Trash2 size={12} />
                <span>Clear History</span>
              </Button>
            )}
          </div>
        }
      >
        {runs.length === 0 ? (
          <div className="ds-empty-state">No test history matches the current filters.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Project</th>
                  <th>Framework</th>
                  <th>Status</th>
                  <th>Summary</th>
                  <th>Duration</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <Link to={`/quality/tests/${r.id}`} className="ds-link mono" onClick={() => setActiveRun(r)}>
                        #{r.id}
                      </Link>
                    </td>
                    <td>{r.project_name || `Project ${r.project_id}`}</td>
                    <td className="mono">{r.framework}</td>
                    <td><Badge variant={statusBadgeVariant(r.status)}>{r.status}</Badge></td>
                    <td className="mono">
                      {r.parsed_available
                        ? `${r.passed_tests ?? 0} pass / ${r.failed_tests ?? 0} fail / ${r.total_tests ?? 0} total`
                        : 'No structured report'}
                    </td>
                    <td className="mono">{r.duration !== null ? `${r.duration}s` : '—'}</td>
                    <td>
                      <div className="ds-table__actions">
                        <Button variant="secondary" size="sm" onClick={() => setActiveRun(r)}>
                          Inspect
                        </Button>
                        <Button variant="secondary" size="sm" onClick={() => handleRerun(r.id)}>
                          Re-run
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          aria-label={`Delete run ${r.id}`}
                          onClick={() => handleDeleteRun(r.id)}
                        >
                          <Trash2 size={12} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={confirmCustomOpen}
        title="Confirm Custom Test Command"
        message={`Execute '${customCommand}' inside the selected project directory?`}
        confirmLabel="Run Command"
        busy={running}
        onConfirm={() => executeTests(true)}
        onCancel={() => setConfirmCustomOpen(false)}
      />

      <ConfirmDialog
        open={confirmClearOpen}
        title="Clear Test History"
        message="Remove all stored test execution history records from DevStation?"
        confirmLabel="Clear History"
        onConfirm={handleClearHistory}
        onCancel={() => setConfirmClearOpen(false)}
      />
    </div>
  );
}
