import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PortsPage } from '../pages/ProcessesPorts/PortsPage';
import { ProcessesPage } from '../pages/ProcessesPorts/ProcessesPage';
import { ServerGroupsPage } from '../pages/Servers/ServerGroupsPage';
import { ServersDashboardPage } from '../pages/Servers/ServersDashboard';
import { TerminalWorkspacePage } from '../pages/Terminal/TerminalWorkspace';
import * as projectService from '../services/projectService';
import * as tsService from '../services/terminalServerService';

vi.mock('../services/terminalServerService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    fetchTerminalWorkspace: vi.fn(),
    fetchCommandHistory: vi.fn(),
    fetchLocalServers: vi.fn(),
    fetchServerGroups: vi.fn(),
    fetchListeningPorts: vi.fn(),
    fetchProcesses: vi.fn(),
  };
});

vi.mock('../services/projectService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    fetchProjects: vi.fn(),
  };
});

describe('Phase 4 Terminal, Local Servers, Groups, Processes & Ports UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    projectService.fetchProjects.mockResolvedValue([
      { id: 1, name: 'DevStation', primary_technology: 'python', path: 'd:\\DevStation' },
    ]);
  });

  it('renders TerminalWorkspacePage with detected shells, presets, and empty session guidance', async () => {
    tsService.fetchTerminalWorkspace.mockResolvedValueOnce({
      shells: [
        { shell_type: 'powershell', display_name: 'Windows PowerShell', available: true, version: '5.1' },
        { shell_type: 'wsl', display_name: 'WSL', available: false, notes: 'No distro installed' },
      ],
      sessions: [],
      profiles: [],
      presets: [{ id: 1, name: 'Git Status', category: 'git', technology: 'any', command: 'git status', is_builtin: true }],
      default_shell: 'powershell',
      conpty_available: true,
      limitations: ['WSL: No distro installed'],
    });
    tsService.fetchCommandHistory.mockResolvedValueOnce([]);

    render(
      <MemoryRouter initialEntries={['/terminal']}>
        <Routes>
          <Route path="/terminal" element={<TerminalWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText('Terminal Workspace')).toBeInTheDocument());
    expect(screen.getByText('Git Status')).toBeInTheDocument();
    expect(screen.getByText('WSL: No distro installed')).toBeInTheDocument();
  });

  it('renders ServersDashboardPage and ServerGroupsPage with real records', async () => {
    tsService.fetchLocalServers.mockResolvedValue([
      {
        id: 10,
        name: 'API Agent',
        project_id: 1,
        project_name: 'DevStation',
        server_type: 'fastapi',
        working_directory: 'd:\\DevStation\\agent',
        startup_command: 'python -m uvicorn main:app',
        expected_port: 8765,
        host: '127.0.0.1',
        status: 'running',
        health_status: 'healthy',
        pid: 1234,
        uptime_seconds: 42,
        last_response_time_ms: 4.5,
      },
    ]);

    render(
      <MemoryRouter initialEntries={['/servers']}>
        <ServersDashboardPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText('API Agent')).toBeInTheDocument());
    expect(screen.getByText(/PID: 1234/i)).toBeInTheDocument();

    tsService.fetchServerGroups.mockResolvedValueOnce([
      {
        id: 2,
        name: 'Core Stack',
        description: 'Frontend + Backend',
        running_count: 1,
        total_count: 1,
        members: [
          {
            id: 1,
            server_id: 10,
            server_name: 'API Agent',
            server_status: 'running',
            expected_port: 8765,
            startup_order: 1,
            depends_on_server_id: null,
            depends_on_server_name: null,
            wait_for_ready: true,
          },
        ],
      },
    ]);

    render(
      <MemoryRouter initialEntries={['/server-groups']}>
        <ServerGroupsPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText('Core Stack')).toBeInTheDocument());
  });

  it('renders PortsPage and ProcessesPage with ownership safety labels', async () => {
    tsService.fetchListeningPorts.mockResolvedValueOnce([
      {
        port: 8765,
        protocol: 'TCP',
        local_address: '127.0.0.1',
        pid: 5555,
        process_name: 'python.exe',
        owned_by_devstation: true,
        associated_server_id: 10,
        associated_server_name: 'API Agent',
        associated_project_name: 'DevStation',
      },
    ]);

    render(
      <MemoryRouter>
        <PortsPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText(':8765')).toBeInTheDocument());
    expect(screen.getByText('API Agent')).toBeInTheDocument();

    tsService.fetchProcesses.mockResolvedValueOnce({
      total: 2,
      devstation_owned_count: 1,
      processes: [
        { pid: 5555, name: 'python.exe', category: 'python', cpu_percent: 2.1, memory_mb: 64.0, owned_by_devstation: true, protected_system: false },
        { pid: 4, name: 'System', category: 'system', cpu_percent: 0.5, memory_mb: 12.0, owned_by_devstation: false, protected_system: true },
      ],
    });

    render(
      <MemoryRouter>
        <ProcessesPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText('Stop Owned')).toBeInTheDocument());
    expect(screen.getByText('System Protected')).toBeInTheDocument();
  });
});
