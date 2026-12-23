import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Bot } from 'lucide-react';
import { describe, expect, it, vi } from 'vitest';
import { DevStationRoutes } from '../App';
import { ModulePlaceholderPage } from '../pages/ModulePlaceholderPage';

function createAgentState(overrides = {}) {
  return {
    status: 'connected',
    health: {
      status: 'healthy',
      service: 'DevStation Agent',
      version: '0.1.0',
      environment: 'development',
      pid: 4321,
      uptime_seconds: 12.5,
      timestamp: '2026-12-22T00:00:00Z',
      data_dir: 'C:\\Users\\test\\.devstation',
      database: {
        connected: true,
        dialect: 'sqlite',
        path: 'C:\\Users\\test\\.devstation\\devstation.db',
        error: null,
      },
      system: {
        platform: 'Windows-11',
        python_version: '3.13.13',
        cpu_percent: 4.2,
        memory_percent: 38.0,
        memory_used_mb: 6144,
        memory_total_mb: 16384,
        disk_percent: 51.0,
      },
    },
    version: {
      name: 'DevStation Agent',
      version: '0.1.0',
      api_prefix: '/api/v1',
      ws_prefix: '/ws/v1',
      python_version: '3.13.13',
      platform: 'Windows-11',
    },
    error: null,
    lastChecked: '2026-12-22T00:00:00Z',
    desktopInfo: null,
    desktopAgentState: null,
    restarting: false,
    retry: vi.fn(),
    restartDesktopAgent: vi.fn(),
    ...overrides,
  };
}

describe('DevStation Frontend Shell', () => {
  it('renders the Overview dashboard with live agent and database details', () => {
    const state = createAgentState();
    render(
      <MemoryRouter initialEntries={['/']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    expect(screen.getAllByText('DevStation').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Agent Connected')).toBeInTheDocument();
    expect(screen.getByText('4321')).toBeInTheDocument();
    expect(screen.getByText('sqlite')).toBeInTheDocument();
    expect(screen.getByText('C:\\Users\\test\\.devstation\\devstation.db')).toBeInTheDocument();
  });

  it('displays error banner and triggers retry when agent is offline', () => {
    const retry = vi.fn();
    const state = createAgentState({
      status: 'error',
      health: null,
      version: null,
      error: 'Unable to reach local DevStation Agent at 127.0.0.1:8765.',
      retry,
    });

    render(
      <MemoryRouter initialEntries={['/']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    expect(screen.getByText('Agent Offline')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('Local Agent Connection Unavailable');

    fireEvent.click(screen.getByRole('button', { name: /^retry$/i }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it('navigates between Overview, AI Assistant, and planned module placeholder', async () => {
    const state = createAgentState();
    render(
      <MemoryRouter initialEntries={['/']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    const assistantLinks = screen.getAllByRole('link', { name: /ai assistant/i });
    fireEvent.click(assistantLinks[0]);

    expect(
      await screen.findByRole('heading', { name: /AI Developer Assistant/i }, { timeout: 8000 })
    ).toBeInTheDocument();

    const overviewLinks = screen.getAllByRole('link', { name: /^overview$/i });
    fireEvent.click(overviewLinks[0]);
    expect(screen.getByText('Agent Service')).toBeInTheDocument();
  }, 15000);

  it('renders ModulePlaceholderPage for planned future modules', () => {
    render(
      <MemoryRouter>
        <ModulePlaceholderPage
          module={{
            id: 'test-future',
            label: 'Future Plugin System',
            icon: Bot,
            phase: 99,
            description: 'Upcoming modular extension framework.',
          }}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('Planned')).toBeInTheDocument();
    expect(screen.getByText(/scheduled for Phase 99/i)).toBeInTheDocument();
  });

  it('toggles sidebar collapsed state', () => {
    const state = createAgentState();
    render(
      <MemoryRouter initialEntries={['/']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    const toggleBtn = screen.getByRole('button', { name: /collapse sidebar/i });
    fireEvent.click(toggleBtn);
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();
  });

  it('loads the lazy API Workbench Collections route cleanly', async () => {
    const state = createAgentState();
    render(
      <MemoryRouter initialEntries={['/api-workbench/collections']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    expect(
      await screen.findByRole('button', { name: /new collection/i }, { timeout: 5000 })
    ).toBeInTheDocument();
    expect(screen.getByLabelText('Search collections')).toBeInTheDocument();
  });

  it('renders /integrations route cleanly', async () => {
    const state = createAgentState();
    render(
      <MemoryRouter initialEntries={['/integrations']}>
        <DevStationRoutes agentState={state} />
      </MemoryRouter>
    );

    expect(
      await screen.findByRole(
        'heading',
        { name: /Universal Tools, Browser Control & MCP/i },
        { timeout: 5000 }
      )
    ).toBeInTheDocument();
  });
});
