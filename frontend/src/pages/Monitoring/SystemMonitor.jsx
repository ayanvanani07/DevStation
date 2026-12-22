import { useEffect, useState } from 'react';
import { RefreshCw, Zap } from 'lucide-react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import {
  formatBytesPerSecond,
  formatDurationSeconds,
  monitoringService,
} from '../../services/monitoringService';
import { MonitoringNav } from './MonitoringNav';

export function SystemMonitor() {
  const [metrics, setMetrics] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      const [sys, hist] = await Promise.all([
        monitoringService.getSystemMetrics(),
        monitoringService.getSystemHistory(40),
      ]);
      setMetrics(sys);
      setHistory(hist);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function sampleAndRefresh() {
    setLoading(true);
    setError('');
    try {
      await monitoringService.sampleNow();
      const [sys, hist] = await Promise.all([
        monitoringService.getSystemMetrics(),
        monitoringService.getSystemHistory(40),
      ]);
      setMetrics(sys);
      setHistory(hist);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      monitoringService.getSystemMetrics(),
      monitoringService.getSystemHistory(40),
    ])
      .then(([sys, hist]) => {
        if (active) {
          setMetrics(sys);
          setHistory(hist);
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

  useLiveEvents((msg) => {
    if (msg?.type === 'monitoring.metrics' && msg.payload) {
      const p = msg.payload;
      setMetrics((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          captured_at: p.captured_at || prev.captured_at,
          cpu: { ...prev.cpu, utilization_percent: p.cpu_percent ?? prev.cpu.utilization_percent },
          memory: {
            ...prev.memory,
            utilization_percent: p.memory_percent ?? prev.memory.utilization_percent,
            used_mb: p.memory_used_mb ?? prev.memory.used_mb,
          },
          network: {
            ...prev.network,
            upload_bps: p.network_upload_bps ?? prev.network.upload_bps,
            download_bps: p.network_download_bps ?? prev.network.download_bps,
          },
          primary_disk_percent: p.disk_percent ?? prev.primary_disk_percent,
        };
      });
      setHistory((prev) => {
        if (!Array.isArray(prev)) return prev;
        const point = {
          id: Date.now(),
          cpu_percent: p.cpu_percent ?? 0,
          memory_percent: p.memory_percent ?? 0,
          captured_at: p.captured_at || new Date().toISOString(),
        };
        return [...prev, point].slice(-40);
      });
    }
  });

  return (
    <div className="mon-page">
      <div className="mon-header">
        <div>
          <h1>System Resources</h1>
          <p className="mon-subtitle">
            Windows host CPU per-core breakdown, memory, storage drives, network throughput, and trend samples.
          </p>
        </div>
        <div className="mon-actions">
          <Button variant="secondary" size="sm" onClick={sampleAndRefresh} disabled={loading}>
            <Zap size={14} />
            <span>Capture Sample</span>
          </Button>
          <Button variant="primary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <MonitoringNav />

      {error && (
        <div className="mon-error" role="alert">
          {error}
        </div>
      )}

      {metrics && (
        <>
          <div className="mon-grid-2">
            <Card
              title="CPU & Logical Cores"
              subtitle={`${metrics.cpu.logical_cores} logical / ${metrics.cpu.physical_cores ?? 'n/a'} physical cores · ${metrics.cpu.frequency_mhz ? `${metrics.cpu.frequency_mhz} MHz` : 'Freq n/a'}`}
              action={<Badge>{metrics.cpu.utilization_percent.toFixed(1)}%</Badge>}
            >
              <div className="mon-core-grid">
                {metrics.cpu.per_core_percent.map((val, idx) => (
                  <div className="mon-core-chip" key={idx}>
                    <div className="mon-kpi-label">Core {idx}</div>
                    <div className="mon-mono">{val.toFixed(1)}%</div>
                    <div className="mon-bar">
                      <div className="mon-bar-fill" style={{ width: `${Math.min(100, val)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card
              title="Memory & Host Information"
              subtitle={`${metrics.host.hostname} · ${metrics.host.os_name} (${metrics.host.architecture})`}
              action={<Badge>{metrics.memory.utilization_percent.toFixed(1)}% RAM</Badge>}
            >
              <div className="mon-list">
                <div className="mon-row">
                  <span className="mon-row-title">Physical RAM</span>
                  <span className="mon-mono">
                    {Math.round(metrics.memory.used_mb)} MB / {Math.round(metrics.memory.total_mb)} MB (Avail {Math.round(metrics.memory.available_mb)} MB)
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">Swap / Pagefile</span>
                  <span className="mon-mono">
                    {Math.round(metrics.memory.swap_used_mb)} MB / {Math.round(metrics.memory.swap_total_mb)} MB ({metrics.memory.swap_percent.toFixed(1)}%)
                  </span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">System Uptime</span>
                  <span className="mon-mono">{formatDurationSeconds(metrics.host.uptime_seconds)}</span>
                </div>
                <div className="mon-row">
                  <span className="mon-row-title">OS Platform</span>
                  <span className="mon-mono">{metrics.host.platform}</span>
                </div>
              </div>
            </Card>
          </div>

          <div className="mon-grid-2">
            <Card title="Storage Drives" subtitle="Mounted local filesystems">
              <div className="mon-list">
                {metrics.drives.map((drv) => (
                  <div className="mon-row" key={drv.mountpoint}>
                    <div style={{ flex: 1 }}>
                      <div className="mon-row-title">
                        {drv.mountpoint} ({drv.fstype || 'FS'})
                      </div>
                      <div className="mon-row-meta">
                        {drv.used_gb} GB used / {drv.total_gb} GB total · {drv.free_gb} GB free
                      </div>
                    </div>
                    <Badge>{drv.utilization_percent.toFixed(1)}%</Badge>
                  </div>
                ))}
              </div>
            </Card>

            <Card
              title="Network Interfaces & Traffic"
              subtitle={`Down: ${formatBytesPerSecond(metrics.network.download_bps)} · Up: ${formatBytesPerSecond(metrics.network.upload_bps)}`}
            >
              <div className="mon-list">
                {metrics.network.interfaces.slice(0, 6).map((ifc) => (
                  <div className="mon-row" key={ifc.name}>
                    <div>
                      <div className="mon-row-title">{ifc.name}</div>
                      <div className="mon-row-meta">
                        {ifc.addresses.join(', ') || 'No address'} {ifc.speed_mbps ? `· ${ifc.speed_mbps} Mbps` : ''}
                      </div>
                    </div>
                    <Badge variant={ifc.is_up ? 'success' : 'default'}>{ifc.is_up ? 'Up' : 'Down'}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Card title="Recent CPU Sampling History" subtitle={`${history.length} retained sample(s)`}>
            {history.length === 0 ? (
              <div className="mon-notice">Click "Capture Sample" to record your first metric snapshot.</div>
            ) : (
              <div className="mon-sparkline" aria-label="CPU history chart">
                {history.map((pt) => (
                  <div
                    key={pt.id}
                    className="mon-spark-bar"
                    style={{ height: `${Math.max(6, Math.min(100, pt.cpu_percent))}%` }}
                    title={`CPU ${pt.cpu_percent.toFixed(1)}% · Mem ${pt.memory_percent.toFixed(1)}% @ ${new Date(pt.captured_at).toLocaleTimeString()}`}
                  />
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
