import { Card } from '../ui/Card';
import { StatusIndicator } from '../ui/StatusIndicator';
import './EnvironmentSummary.css';

function mapHealthIndicator(health) {
  if (health === 'available') return 'connected';
  if (health === 'error') return 'error';
  return 'loading';
}

export function EnvironmentSummary({ summary, system }) {
  if (!summary) return null;

  return (
    <div className="ds-env-summary-grid">
      <Card title="Total Tools" subtitle="Registered detectors">
        <div className="ds-env-metric mono">{summary.total_tools}</div>
        <div className="ds-env-sub">
          Installed: {summary.installed_count} / {summary.total_tools}
        </div>
      </Card>

      <Card title="Available" subtitle="Healthy & ready">
        <div className="ds-env-metric mono">{summary.available_count}</div>
        <div className="ds-env-sub">
          <StatusIndicator
            state={mapHealthIndicator(summary.overall_health)}
            label={`Overall: ${summary.overall_health}`}
          />
        </div>
      </Card>

      <Card title="Warnings" subtitle="Partial or daemon stopped">
        <div className="ds-env-metric mono">{summary.warning_count}</div>
        <div className="ds-env-sub">Errors: {summary.error_count}</div>
      </Card>

      <Card title="Missing Tools" subtitle="Not detected on system">
        <div className="ds-env-metric mono">{summary.missing_count}</div>
        <div className="ds-env-sub mono">
          Last scan: {new Date(summary.last_scan_at).toLocaleTimeString()}
        </div>
      </Card>

      {system && (
        <Card title="Host Environment" subtitle={`${system.os} ${system.os_release}`}>
          <div className="ds-env-host mono">
            <div>{system.architecture} · {system.cpu_count} CPUs</div>
            <div>PATH entries: {system.path_entries_count}</div>
            <div>
              RAM free: {Math.round(system.memory_available_mb)} / {Math.round(system.memory_total_mb)} MB
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
