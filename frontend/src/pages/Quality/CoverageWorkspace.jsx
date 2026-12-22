import { AlertTriangle, Play, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import { getProjectCoverage, runProjectCoverage } from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function CoverageWorkspacePage() {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [coverage, setCoverage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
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
    Promise.resolve()
      .then(() => {
        if (active) setLoading(true);
        return getProjectCoverage(Number(projectId));
      })
      .then((res) => {
        if (!active) return;
        setCoverage(res);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load coverage.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleRefresh = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const res = await getProjectCoverage(Number(projectId));
      setCoverage(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load coverage.');
    } finally {
      setLoading(false);
    }
  };

  const handleRunCoverage = async () => {
    if (!projectId) return;
    setRunning(true);
    setError(null);
    try {
      const res = await runProjectCoverage(Number(projectId), {});
      setCoverage(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Coverage execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const formatPct = (val) => (val !== null && val !== undefined ? `${val}%` : 'Unavailable');

  return (
    <div className="ds-quality-page">
      <QualityNav
        rightSlot={
          <div className="ds-quality-toolbar">
            <select
              aria-label="Coverage project"
              className="ds-input"
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
            >
              {projects.length === 0 ? (
                <option value="">No registered projects</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))
              )}
            </select>
            <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={!projectId || loading}>
              <RefreshCw size={13} />
              <span>Refresh</span>
            </Button>
            <Button variant="primary" size="sm" onClick={handleRunCoverage} disabled={!projectId || running}>
              <Play size={13} />
              <span>{running ? 'Analyzing...' : 'Run Coverage'}</span>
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

      {!coverage || !coverage.has_report ? (
        <Card title="Code Coverage" subtitle="Supports Coverage.py JSON, Cobertura XML, LCOV, and Vitest/Jest JSON summary.">
          <div className="ds-empty-state">
            {loading
              ? 'Loading coverage data...'
              : (coverage?.diagnostic || 'No coverage report found yet for the selected project.')}
          </div>
        </Card>
      ) : (
        <>
          <div className="ds-quality-stats">
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Line Coverage</span>
              <span className="ds-quality-stat__value">{formatPct(coverage.line_coverage)}</span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Statement Coverage</span>
              <span className="ds-quality-stat__value">{formatPct(coverage.statement_coverage)}</span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Branch Coverage</span>
              <span className="ds-quality-stat__value">{formatPct(coverage.branch_coverage)}</span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Function Coverage</span>
              <span className="ds-quality-stat__value">{formatPct(coverage.function_coverage)}</span>
            </div>
            <div className="ds-quality-stat">
              <span className="ds-quality-stat__label">Covered / Total Lines</span>
              <span className="ds-quality-stat__value mono">
                {coverage.covered_lines ?? '—'} / {coverage.total_lines ?? '—'}
              </span>
            </div>
          </div>

          <Card
            title="File-Level Coverage Breakdown"
            subtitle={`Format: ${coverage.report_format} • Source: ${coverage.report_path} • Generated: ${coverage.generated_at ? new Date(coverage.generated_at).toLocaleString() : '—'}`}
            action={
              coverage.is_stale ? (
                <Badge variant="warning">Stale Report</Badge>
              ) : (
                <Badge variant="success">Current</Badge>
              )
            }
          >
            {coverage.file_breakdown.length === 0 ? (
              <div className="ds-empty-state">Report contains overall totals without per-file rows.</div>
            ) : (
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Line Coverage</th>
                      <th>Covered / Total</th>
                      <th>Uncovered Lines</th>
                    </tr>
                  </thead>
                  <tbody>
                    {coverage.file_breakdown.map((f, idx) => (
                      <tr key={`${f.file_path || idx}`}>
                        <td className="mono" style={{ fontSize: '12px' }}>{f.file_path || 'unknown'}</td>
                        <td className="mono">{formatPct(f.line_coverage)}</td>
                        <td className="mono">{f.covered_lines ?? '—'} / {f.total_lines ?? '—'}</td>
                        <td className="mono" style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
                          {f.uncovered_lines && f.uncovered_lines.length > 0
                            ? f.uncovered_lines.slice(0, 20).join(', ')
                            : 'None'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
