import { AlertTriangle, ExternalLink, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { getQualityDashboard, statusBadgeVariant } from '../../services/qualityService';
import { QualityNav } from './QualityNav';
import './Quality.css';

export function QualityDashboardPage() {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadDashboard = () => {
    setLoading(true);
    getQualityDashboard()
      .then((data) => {
        setDashboard(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load quality dashboard.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let active = true;
    getQualityDashboard()
      .then((data) => {
        if (!active) return;
        setDashboard(data);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load quality dashboard.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const projects = dashboard?.projects || [];
  const recentTests = dashboard?.recent_tests || [];
  const recentActivity = dashboard?.recent_activity || [];

  const healthyCount = projects.filter((p) => p.quality_status === 'Healthy').length;
  const failingCount = projects.filter((p) => p.quality_status === 'Failing').length;
  const attentionCount = projects.filter((p) => p.quality_status === 'Needs Attention').length;
  const uncheckedCount = projects.filter((p) => p.quality_status === 'Not Checked').length;

  return (
    <div className="ds-quality-page">
      <QualityNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={loadDashboard} disabled={loading}>
            <RefreshCw size={13} />
            <span>Refresh</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-quality-stats">
        <div className="ds-quality-stat">
          <span className="ds-quality-stat__label">Registered Projects</span>
          <span className="ds-quality-stat__value">{projects.length}</span>
        </div>
        <div className="ds-quality-stat">
          <span className="ds-quality-stat__label">Healthy</span>
          <span className="ds-quality-stat__value">{healthyCount}</span>
        </div>
        <div className="ds-quality-stat">
          <span className="ds-quality-stat__label">Needs Attention</span>
          <span className="ds-quality-stat__value">{attentionCount}</span>
        </div>
        <div className="ds-quality-stat">
          <span className="ds-quality-stat__label">Failing</span>
          <span className="ds-quality-stat__value">{failingCount}</span>
        </div>
        <div className="ds-quality-stat">
          <span className="ds-quality-stat__label">Not Checked</span>
          <span className="ds-quality-stat__value">{uncheckedCount}</span>
        </div>
      </div>

      <Card
        title="Project Quality Overview"
        subtitle="Computed transparently from actual executed tests, linters, type checks, and coverage reports."
        action={
          <Link to="/quality/tests">
            <Button variant="primary" size="sm">Open Test Runner</Button>
          </Link>
        }
      >
        {loading && !dashboard ? (
          <div className="ds-empty-state">Loading project quality metrics...</div>
        ) : projects.length === 0 ? (
          <div className="ds-empty-state">
            No DevStation projects registered yet. Add a project in Projects first.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Status</th>
                  <th>Latest Tests</th>
                  <th>Coverage</th>
                  <th>Lint / Types</th>
                  <th>Contributing Checks</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {projects.map((proj) => (
                  <tr key={proj.project_id}>
                    <td>
                      <Link to={`/quality/projects/${proj.project_id}`} className="ds-link">
                        <strong>{proj.project_name}</strong>
                      </Link>
                      <div className="mono" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                        {proj.project_path}
                      </div>
                    </td>
                    <td>
                      <Badge variant={statusBadgeVariant(proj.quality_status)}>
                        {proj.quality_status}
                      </Badge>
                    </td>
                    <td>
                      {proj.latest_test_run ? (
                        <div>
                          <Badge variant={statusBadgeVariant(proj.latest_test_run.status)}>
                            {proj.latest_test_run.status}
                          </Badge>
                          <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: 4 }}>
                            {proj.latest_test_run.parsed_available
                              ? `${proj.latest_test_run.passed_tests ?? 0}/${proj.latest_test_run.total_tests ?? 0} passed`
                              : proj.latest_test_run.framework}
                          </div>
                        </div>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>Not run</span>
                      )}
                    </td>
                    <td>
                      {proj.coverage_percentage !== null && proj.coverage_percentage !== undefined
                        ? `${proj.coverage_percentage}%`
                        : 'Unavailable'}
                    </td>
                    <td style={{ fontSize: '12px' }}>
                      <div>Lint: {proj.lint_errors} err / {proj.lint_warnings} warn</div>
                      <div>Types: {proj.type_errors} err</div>
                    </td>
                    <td>
                      {proj.contributing_checks.length === 0 ? (
                        <span style={{ color: 'var(--text-muted)', fontSize: '12px' }}>No checks recorded</span>
                      ) : (
                        <div className="ds-quality-contrib">
                          {proj.contributing_checks.map((c) => (
                            <span key={c} className="ds-quality-chip">{c}</span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td>
                      <Link to={`/quality/projects/${proj.project_id}`}>
                        <Button variant="secondary" size="sm">
                          <ExternalLink size={12} />
                          <span>Inspect</span>
                        </Button>
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="ds-quality-grid-2">
        <Card
          title="Recent Test Runs"
          subtitle="Persisted execution results."
          action={
            <Link to="/quality/tests">
              <Button variant="secondary" size="sm">View All</Button>
            </Link>
          }
        >
          {recentTests.length === 0 ? (
            <div className="ds-empty-state">No test runs recorded yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Run</th>
                    <th>Project</th>
                    <th>Framework</th>
                    <th>Status</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {recentTests.slice(0, 8).map((r) => (
                    <tr key={r.id}>
                      <td>
                        <Link to={`/quality/tests/${r.id}`} className="ds-link mono">
                          #{r.id}
                        </Link>
                      </td>
                      <td>{r.project_name || `Project ${r.project_id}`}</td>
                      <td className="mono">{r.framework}</td>
                      <td>
                        <Badge variant={statusBadgeVariant(r.status)}>{r.status}</Badge>
                      </td>
                      <td className="mono">{r.duration !== null ? `${r.duration}s` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card title="Recent Quality Activity" subtitle="Audited scans, runs, lint checks, and formatting events.">
          {recentActivity.length === 0 ? (
            <div className="ds-empty-state">No quality activity logged yet.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Message</th>
                  </tr>
                </thead>
                <tbody>
                  {recentActivity.slice(0, 8).map((act) => (
                    <tr key={act.id}>
                      <td className="mono" style={{ fontSize: '12px' }}>{act.action}</td>
                      <td style={{ fontSize: '12px' }}>{act.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
