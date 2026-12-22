import { useEffect, useState } from 'react';
import { Save, Trash2 } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { monitoringService } from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function MonitoringSettings() {
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    monitoringService
      .getPreferences()
      .then((res) => {
        if (active) {
          setForm(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message);
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSave(e) {
    e.preventDefault();
    if (!form) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const updated = await monitoringService.updatePreferences({
        metrics_poll_interval_seconds: Number(form.metrics_poll_interval_seconds),
        process_poll_interval_seconds: Number(form.process_poll_interval_seconds),
        retention_days: Number(form.retention_days),
        max_snapshot_rows: Number(form.max_snapshot_rows),
        max_activity_rows: Number(form.max_activity_rows),
        cpu_warning_threshold: Number(form.cpu_warning_threshold),
        cpu_critical_threshold: Number(form.cpu_critical_threshold),
        memory_warning_threshold: Number(form.memory_warning_threshold),
        memory_critical_threshold: Number(form.memory_critical_threshold),
        disk_warning_threshold: Number(form.disk_warning_threshold),
        disk_critical_threshold: Number(form.disk_critical_threshold),
        enable_resource_alerts: Boolean(form.enable_resource_alerts),
        enable_docker_alerts: Boolean(form.enable_docker_alerts),
        enable_desktop_notifications: Boolean(form.enable_desktop_notifications),
      });
      setForm(updated);
      setNotice('Monitoring thresholds, polling intervals, and retention policies saved.');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleRunRetention() {
    setError('');
    setNotice('');
    try {
      const res = await monitoringService.runRetention();
      setNotice(
        `Retention cleanup pruned ${res.deleted_snapshots} snapshot(s), ${res.deleted_events} event(s), and ${res.deleted_resolved_alerts} old alert(s).`
      );
    } catch (err) {
      setError(err.message);
    }
  }

  function updateField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>Monitoring Preferences</h1>
          <p className="mon-subtitle">
            Configure resource alert thresholds, sampling cadence, and bounded database retention rules.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="secondary" size="sm" onClick={handleRunRetention}>
            <Trash2 size={14} />
            <span>Run Retention Cleanup</span>
          </Button>
        </div>
      </div>

      <MonitoringNav />

      {error && (
        <div className="mon-error" role="alert">
          {error}
        </div>
      )}
      {notice && <div className="mon-notice">{notice}</div>}

      {!loading && form && (
        <form onSubmit={handleSave}>
          <Card title="Sampling, Retention & Alert Thresholds">
            <div className="mon-form-grid">
              <div className="mon-field">
                <label htmlFor="metrics-poll">Metrics Poll Interval (2-60s)</label>
                <input
                  id="metrics-poll"
                  type="number"
                  min={2}
                  max={60}
                  className="mon-input"
                  value={form.metrics_poll_interval_seconds}
                  onChange={(e) => updateField('metrics_poll_interval_seconds', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="process-poll">Process Poll Interval (2-60s)</label>
                <input
                  id="process-poll"
                  type="number"
                  min={2}
                  max={60}
                  className="mon-input"
                  value={form.process_poll_interval_seconds}
                  onChange={(e) => updateField('process_poll_interval_seconds', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="retention-days">Retention Window (days)</label>
                <input
                  id="retention-days"
                  type="number"
                  min={1}
                  max={90}
                  className="mon-input"
                  value={form.retention_days}
                  onChange={(e) => updateField('retention_days', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="max-snaps">Max Retained Metric Snapshots</label>
                <input
                  id="max-snaps"
                  type="number"
                  min={60}
                  max={5000}
                  className="mon-input"
                  value={form.max_snapshot_rows}
                  onChange={(e) => updateField('max_snapshot_rows', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="cpu-warn">CPU Warning Threshold (%)</label>
                <input
                  id="cpu-warn"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.cpu_warning_threshold}
                  onChange={(e) => updateField('cpu_warning_threshold', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="cpu-crit">CPU Critical Threshold (%)</label>
                <input
                  id="cpu-crit"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.cpu_critical_threshold}
                  onChange={(e) => updateField('cpu_critical_threshold', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="mem-warn">Memory Warning Threshold (%)</label>
                <input
                  id="mem-warn"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.memory_warning_threshold}
                  onChange={(e) => updateField('memory_warning_threshold', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="mem-crit">Memory Critical Threshold (%)</label>
                <input
                  id="mem-crit"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.memory_critical_threshold}
                  onChange={(e) => updateField('memory_critical_threshold', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="disk-warn">Disk Warning Threshold (%)</label>
                <input
                  id="disk-warn"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.disk_warning_threshold}
                  onChange={(e) => updateField('disk_warning_threshold', e.target.value)}
                />
              </div>
              <div className="mon-field">
                <label htmlFor="disk-crit">Disk Critical Threshold (%)</label>
                <input
                  id="disk-crit"
                  type="number"
                  step="1"
                  className="mon-input"
                  value={form.disk_critical_threshold}
                  onChange={(e) => updateField('disk_critical_threshold', e.target.value)}
                />
              </div>
            </div>

            <div className="mon-list" style={{ marginTop: '1rem' }}>
              <label className="mon-checkbox-row">
                <input
                  type="checkbox"
                  checked={form.enable_resource_alerts}
                  onChange={(e) => updateField('enable_resource_alerts', e.target.checked)}
                />
                <span>Enable automatic CPU, RAM, and Disk alerts</span>
              </label>
              <label className="mon-checkbox-row">
                <input
                  type="checkbox"
                  checked={form.enable_docker_alerts}
                  onChange={(e) => updateField('enable_docker_alerts', e.target.checked)}
                />
                <span>Enable Docker Engine availability alerts</span>
              </label>
              <label className="mon-checkbox-row">
                <input
                  type="checkbox"
                  checked={form.enable_desktop_notifications}
                  onChange={(e) => updateField('enable_desktop_notifications', e.target.checked)}
                />
                <span>Enable desktop notification events</span>
              </label>
            </div>

            <div className="mon-actions" style={{ marginTop: '1.1rem' }}>
              <Button variant="primary" type="submit" disabled={saving}>
                <Save size={14} />
                <span>{saving ? 'Saving...' : 'Save Preferences'}</span>
              </Button>
            </div>
          </Card>
        </form>
      )}
    </div>
  );
}
