import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { EnvironmentPage } from '../pages/Environment/Environment';
import * as envService from '../services/environmentService';

vi.mock('../services/environmentService');

const MOCK_OVERVIEW = {
  summary: {
    total_tools: 3,
    installed_count: 2,
    available_count: 1,
    warning_count: 1,
    missing_count: 1,
    error_count: 0,
    unknown_count: 0,
    overall_health: 'warning',
    last_scan_at: '2026-12-22T01:45:00Z',
    cached: false,
  },
  tools: [
    {
      tool_id: 'python',
      display_name: 'Python',
      category: 'language',
      installed: true,
      version: '3.13.13',
      executable_path: 'C:\\Python313\\python.exe',
      installation_source: 'PATH',
      in_path: true,
      detected_at: '2026-12-22T01:45:00Z',
      health: 'available',
      diagnostic_message: 'Python 3.13.13 is available.',
      installations: [
        {
          executable_path: 'C:\\Python313\\python.exe',
          version: '3.13.13',
          source: 'PATH',
          in_path: true,
          label: 'PATH (python)',
        },
      ],
      details: {},
      docs_url: 'https://docs.python.org/3/',
    },
    {
      tool_id: 'docker',
      display_name: 'Docker',
      category: 'container',
      installed: true,
      version: '29.6.1',
      executable_path: 'C:\\Program Files\\Docker\\docker.exe',
      installation_source: 'PATH',
      in_path: true,
      detected_at: '2026-12-22T01:45:00Z',
      health: 'warning',
      diagnostic_message: 'Docker CLI is installed, but the Docker daemon is not running.',
      installations: [],
      details: { daemon_running: false, engine_status: 'daemon_unavailable' },
      docs_url: 'https://docs.docker.com/',
    },
    {
      tool_id: 'go',
      display_name: 'Go',
      category: 'language',
      installed: false,
      version: null,
      executable_path: null,
      installation_source: 'none',
      in_path: false,
      detected_at: '2026-12-22T01:45:00Z',
      health: 'missing',
      diagnostic_message: 'Go was not found on PATH.',
      installations: [],
      details: {},
      docs_url: 'https://go.dev/doc/',
    },
  ],
  diagnostics: [
    {
      tool_id: 'docker',
      display_name: 'Docker',
      category: 'container',
      health: 'warning',
      message: 'Docker CLI is installed, but the Docker daemon is not running.',
      guidance: 'Start Docker Desktop.',
    },
  ],
  system: {
    os: 'Windows',
    os_release: '11',
    platform: 'Windows-11',
    architecture: 'AMD64',
    hostname: 'DEVBOX',
    python_version: '3.13.13',
    path_entries_count: 14,
    cpu_count: 16,
    memory_total_mb: 32768,
    memory_available_mb: 16384,
    disk_free_gb: 200,
  },
};

describe('EnvironmentPage', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    envService.fetchPythonInterpreters.mockResolvedValue({
      current_agent_interpreter: 'C:\\Python313\\python.exe',
      installations: [],
      virtual_environments: [],
    });
    envService.fetchNodeVersions.mockResolvedValue({
      node_installed: true,
      active_version: '26.3.1',
      executable_path: 'C:\\Program Files\\nodejs\\node.exe',
      installations: [],
      version_managers: [],
    });
  });

  it('renders loading state, summary metrics, tools, search, and filters', async () => {
    envService.fetchEnvironmentOverview.mockResolvedValue(MOCK_OVERVIEW);
    envService.triggerEnvironmentScan.mockResolvedValue(MOCK_OVERVIEW);

    render(<EnvironmentPage />);

    expect(screen.getByText(/Scanning installed runtimes/i)).toBeInTheDocument();
    expect(await screen.findByText('Python')).toBeInTheDocument();
    expect(screen.getByText('Docker')).toBeInTheDocument();
    expect(screen.getByText('Go')).toBeInTheDocument();

    // Search filters tools
    fireEvent.change(screen.getByLabelText('Search environment tools'), {
      target: { value: 'Docker' },
    });
    expect(screen.queryByText('Python')).not.toBeInTheDocument();
    expect(screen.getByText('Docker')).toBeInTheDocument();

    // Reset search & filter by missing
    fireEvent.change(screen.getByLabelText('Search environment tools'), {
      target: { value: '' },
    });
    fireEvent.change(screen.getByLabelText('Filter by installation status'), {
      target: { value: 'missing' },
    });
    expect(screen.queryByText('Python')).not.toBeInTheDocument();
    expect(screen.getByText('Go')).toBeInTheDocument();

    // Reset installed filter & trigger manual scan
    fireEvent.change(screen.getByLabelText('Filter by installation status'), {
      target: { value: 'all' },
    });
    fireEvent.click(screen.getByRole('button', { name: /scan environment/i }));
    await waitFor(() => expect(envService.triggerEnvironmentScan).toHaveBeenCalledTimes(1));

    // Toggle diagnostics panel
    fireEvent.click(screen.getByRole('button', { name: /view diagnostics/i }));
    expect(screen.getByText('Start Docker Desktop.')).toBeInTheDocument();
  });

  it('renders error alert and retries scan when backend fails', async () => {
    envService.fetchEnvironmentOverview.mockRejectedValue(new Error('Agent offline'));
    envService.triggerEnvironmentScan.mockResolvedValue(MOCK_OVERVIEW);

    render(<EnvironmentPage />);

    expect(await screen.findByRole('alert')).toHaveTextContent('Environment Scan Failed');
    expect(screen.getByRole('alert')).toHaveTextContent('Agent offline');

    fireEvent.click(screen.getByRole('button', { name: /retry scan/i }));
    expect(await screen.findByText('Python')).toBeInTheDocument();
  });
});
