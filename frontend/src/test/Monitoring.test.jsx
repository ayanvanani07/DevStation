import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ActivityTimeline } from '../pages/Monitoring/ActivityTimeline';
import { AlertsPage } from '../pages/Monitoring/AlertsPage';
import { DockerMonitor } from '../pages/Monitoring/DockerMonitor';
import { MonitoringDashboard } from '../pages/Monitoring/MonitoringDashboard';
import { MonitoringSettings } from '../pages/Monitoring/MonitoringSettings';
import { ProcessMonitor } from '../pages/Monitoring/ProcessMonitor';
import { ServerMonitor } from '../pages/Monitoring/ServerMonitor';
import { SystemMonitor } from '../pages/Monitoring/SystemMonitor';
import { monitoringService } from '../services/monitoringService';

vi.mock('../services/monitoringService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    monitoringService: {
      getDashboard: vi.fn(),
      getHealth: vi.fn(),
      getSystemMetrics: vi.fn(),
      getSystemHistory: vi.fn(),
      sampleNow: vi.fn(),
      listProcesses: vi.fn(),
      stopProcess: vi.fn(),
      listServers: vi.fn(),
      getDockerSummary: vi.fn(),
      listActivity: vi.fn(),
      listAlerts: vi.fn(),
      evaluateAlerts: vi.fn(),
      markAlertRead: vi.fn(),
      dismissAlert: vi.fn(),
      resolveAlert: vi.fn(),
      getPreferences: vi.fn(),
      updatePreferences: vi.fn(),
      runRetention: vi.fn(),
    },
  };
});

const SAMPLE_SYSTEM = {
  captured_at: '2026-12-22T12:00:00Z',
  cpu: { utilization_percent: 22.5, logical_cores: 8, physical_cores: 4, frequency_mhz: 3200, per_core_percent: [20, 25] },
  memory: { total_mb: 16384, used_mb: 8192, available_mb: 8192, utilization_percent: 50.0, swap_total_mb: 2048, swap_used_mb: 256, swap_percent: 12.5 },
  drives: [{ device: 'C:\\', mountpoint: 'C:\\', fstype: 'NTFS', total_gb: 500, used_gb: 250, free_gb: 250, utilization_percent: 50.0 }],
  primary_disk_percent: 50.0,
  network: { upload_bps: 2048, download_bps: 10240, bytes_sent: 1000, bytes_recv: 5000, interfaces: [{ name: 'Ethernet', is_up: true, speed_mbps: 1000, addresses: ['192.168.1.10'] }] },
  host: { os_name: 'Windows', os_version: '11', platform: 'Windows-11', architecture: 'AMD64', hostname: 'DEVBOX', uptime_seconds: 3600 },
  warnings: [],
};

describe('Phase 13 Monitoring & Activity Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders MonitoringDashboard with real component health and operational metrics', async () => {
    monitoringService.getDashboard.mockResolvedValueOnce({
      system: SAMPLE_SYSTEM,
      health: {
        overall_status: 'healthy',
        checked_at: '2026-12-22T12:00:00Z',
        agent_pid: 9001,
        agent_uptime_seconds: 120,
        components: [
          { component_id: 'agent_api', name: 'Local Agent API', status: 'healthy', summary: 'Running PID 9001' },
        ],
      },
      docker: { daemon_running: false, health_status: 'daemon_stopped', running_count: 0, total_count: 0 },
      servers: { phase4_implemented: false, running_count: 0, servers: [], message: 'Planned' },
      processes: { total: 10, devstation_owned_count: 1, development_count: 4, items: [] },
      operational: {
        projects_total: 3,
        database_connections_total: 1,
        api_requests_24h: 12,
        api_failures_24h: 1,
        test_runs_recent: 4,
        deployments_recent: 2,
        active_workflows: 1,
        unread_alerts: 1,
        active_alerts: 1,
      },
      recent_activity: [
        { uid: 'event:1', source_module: 'git', severity: 'info', title: 'Fetched origin', message: 'Up to date', status: 'completed', created_at: '2026-12-22T12:00:00Z' },
      ],
      active_alerts: [
        { id: 7, severity: 'warning', title: 'High CPU', message: 'CPU reached 88%', occurrence_count: 2 },
      ],
      history: [],
    });

    render(
      <MemoryRouter>
        <MonitoringDashboard />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText('22.5%')).toBeInTheDocument());
    expect(screen.getByText('Local Agent API')).toBeInTheDocument();
    expect(screen.getByText(/High CPU/i)).toBeInTheDocument();
    expect(screen.getByText(/Fetched origin/i)).toBeInTheDocument();
  });

  it('renders SystemMonitor and ServerMonitor honest empty state', async () => {
    monitoringService.getSystemMetrics.mockResolvedValueOnce(SAMPLE_SYSTEM);
    monitoringService.getSystemHistory.mockResolvedValueOnce([{ id: 1, cpu_percent: 22.5, memory_percent: 50.0, captured_at: '2026-12-22T12:00:00Z' }]);

    render(
      <MemoryRouter>
        <SystemMonitor />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText('Core 0')).toBeInTheDocument());
    expect(screen.getByText(/Ethernet/i)).toBeInTheDocument();

    monitoringService.listServers.mockResolvedValueOnce({
      phase4_implemented: false,
      status: 'not_implemented',
      message: 'Phase 4 (Local Server Management & Integrated Terminal) is still Planned.',
      total: 0,
      running_count: 0,
      servers: [],
    });

    render(
      <MemoryRouter>
        <ServerMonitor />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getAllByText(/Phase 4/i).length).toBeGreaterThan(0));
  });

  it('renders ProcessMonitor and confirms stopping a DevStation-owned subprocess', async () => {
    monitoringService.listProcesses.mockResolvedValue({
      total: 2,
      devstation_owned_count: 1,
      development_count: 2,
      captured_at: '2026-12-22T12:00:00Z',
      items: [
        { pid: 4001, name: 'pytest.exe', category: 'python', status: 'running', cpu_percent: 12.0, memory_mb: 88.5, owned_by_devstation: true, ownership_reason: 'Quality Test Run #4', is_protected: false, can_stop: true },
        { pid: 4, name: 'System', category: 'other', status: 'running', cpu_percent: 1.0, memory_mb: 16.0, owned_by_devstation: false, is_protected: true, can_stop: false },
      ],
    });
    monitoringService.stopProcess.mockResolvedValueOnce({ pid: 4001, name: 'pytest.exe', stopped: true, message: "Managed process 'pytest.exe' (PID 4001) stopped." });

    render(
      <MemoryRouter>
        <ProcessMonitor />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText('pytest.exe')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /stop/i }));
    expect(screen.getByText(/Stop DevStation-Managed Process/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /stop process/i }));
    await waitFor(() => expect(monitoringService.stopProcess).toHaveBeenCalledWith(4001, { confirm: true, reason: 'Stopped from DevStation Process Monitor' }));
  });

  it('renders DockerMonitor, ActivityTimeline, AlertsPage, and MonitoringSettings', async () => {
    monitoringService.getDockerSummary.mockResolvedValueOnce({
      available: true,
      daemon_running: true,
      health_status: 'healthy',
      cli_version: '29.6.1',
      compose_version: '5.2.0',
      active_context: 'desktop-linux',
      diagnostic_message: 'Docker healthy',
      running_count: 1,
      stopped_count: 0,
      total_count: 1,
      compose_project_count: 1,
      containers: [{ id: 'abc', short_id: 'abc', name: 'api-db', image: 'postgres:16', state: 'running', status: 'Up 1h', cpu_percent: 1.2, memory_usage_text: '100MiB / 1GiB', memory_percent: 8.5 }],
    });
    render(<MemoryRouter><DockerMonitor /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('api-db')).toBeInTheDocument());

    monitoringService.listActivity.mockResolvedValueOnce({
      total: 1,
      page: 1,
      page_size: 25,
      has_more: false,
      items: [{ uid: 'test:1', source_module: 'quality', severity: 'info', title: 'Pytest passed', message: '57 passed', status: 'Passed', created_at: '2026-12-22T12:00:00Z' }],
    });
    render(<MemoryRouter><ActivityTimeline /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('Pytest passed')).toBeInTheDocument());

    monitoringService.listAlerts.mockResolvedValue({
      total: 1,
      unread_count: 1,
      active_count: 1,
      items: [{ id: 10, dedupe_key: 'system:cpu_high', source_module: 'system', severity: 'warning', title: 'High CPU', message: '88%', is_read: false, is_dismissed: false, is_resolved: false, occurrence_count: 1, last_seen_at: '2026-12-22T12:00:00Z' }],
    });
    monitoringService.resolveAlert.mockResolvedValueOnce({ alert: { id: 10, is_resolved: true }, message: 'Condition verified and alert resolved.' });
    render(<MemoryRouter><AlertsPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('High CPU')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /verify & resolve/i }));
    await waitFor(() => expect(monitoringService.resolveAlert).toHaveBeenCalledWith(10));

    const initialPrefs = {
      metrics_poll_interval_seconds: 5,
      process_poll_interval_seconds: 5,
      retention_days: 14,
      max_snapshot_rows: 720,
      max_activity_rows: 2000,
      cpu_warning_threshold: 85,
      cpu_critical_threshold: 95,
      memory_warning_threshold: 85,
      memory_critical_threshold: 95,
      disk_warning_threshold: 88,
      disk_critical_threshold: 95,
      enable_resource_alerts: true,
      enable_docker_alerts: true,
      enable_desktop_notifications: true,
      updated_at: '2026-12-22T12:00:00Z',
    };
    monitoringService.getPreferences.mockResolvedValueOnce(initialPrefs);
    monitoringService.updatePreferences.mockResolvedValueOnce({
      ...initialPrefs,
      metrics_poll_interval_seconds: 10,
    });
    render(<MemoryRouter><MonitoringSettings /></MemoryRouter>);
    await waitFor(() => expect(screen.getByLabelText(/Metrics Poll Interval/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /save preferences/i }));
    await waitFor(() => expect(monitoringService.updatePreferences).toHaveBeenCalled());
  });
});
