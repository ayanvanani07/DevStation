import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { CapabilitiesPage, ReleaseInfoPage, SystemOverviewPage } from '../pages/System';
import { systemIntelligenceService } from '../services/systemIntelligenceService';

vi.mock('../services/systemIntelligenceService', () => ({
  systemIntelligenceService: {
    getPlatform: vi.fn(),
    getAdapters: vi.fn(),
    getCapabilities: vi.fn(),
    getVersionOverview: vi.fn(),
    getCompatibility: vi.fn(),
    getUpdateStatus: vi.fn(),
    getUpdatePreferences: vi.fn(),
    updateReleaseChannel: vi.fn(),
    getReleaseNotes: vi.fn(),
  },
}));

describe('Universal System Intelligence & Version Governance UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders SystemOverviewPage with host profile, adapter matrix, and compatibility banner', async () => {
    systemIntelligenceService.getPlatform.mockResolvedValueOnce({
      active_adapter_id: 'windows-native',
      platform: {
        platform_family: 'windows',
        os_name: 'Windows',
        distro_name: 'Windows 11',
        os_version: '10.0.26100',
        os_build: '26100',
        architecture: 'x64',
        cpu_logical_cores: 16,
        hostname: 'DEVBOX-01',
        python_version: '3.13.13',
        display_server: 'DWM (Windows Desktop)',
        wsl_available: true,
        runtime_verified_host: true,
      },
      privileges: {
        privilege_level: 'standard_user',
        elevation_mechanism: 'uac',
        is_elevated: false,
        details: 'Running as standard Windows user under UAC protection.',
        warnings: [],
      },
      adapters: [
        {
          adapter_id: 'windows-native',
          platform_family: 'windows',
          display_name: 'Windows Native Adapter',
          adapter_version: '1.0.0',
          active_on_host: true,
          runtime_verified_on_host: true,
          verification_status: 'verified_host',
          notes: 'Primary production adapter.',
        },
        {
          adapter_id: 'macos-native',
          platform_family: 'macos',
          display_name: 'macOS Native Adapter',
          adapter_version: '1.0.0',
          active_on_host: false,
          runtime_verified_on_host: false,
          verification_status: 'contract_only',
          notes: 'macOS contract registered.',
        },
      ],
      summary: { total: 16, available: 15, degraded: 1 },
    });

    render(
      <MemoryRouter>
        <SystemOverviewPage
          agentState={{
            compatibility: {
              compatible: true,
              severity: 'ok',
              agent_version: '1.0.0-rc.1',
              api_version: '1.0.0',
              schema_version: '0016',
              schema_head: '0016',
              recommended_action: 'All versions and schema contracts align.',
            },
          }}
        />
      </MemoryRouter>
    );

    expect(await screen.findByText('Windows Native Adapter')).toBeInTheDocument();
    expect(screen.getByText('verified_host')).toBeInTheDocument();
    expect(screen.getByText('contract_only')).toBeInTheDocument();
    expect(screen.getByText(/All versions and schema contracts align/i)).toBeInTheDocument();
  });

  it('filters capabilities cleanly in CapabilitiesPage', async () => {
    systemIntelligenceService.getCapabilities.mockResolvedValueOnce({
      active_adapter_id: 'windows-native',
      client_context: 'desktop',
      capabilities: [
        {
          capability_id: 'core.agent',
          display_name: 'Core Agent & SQLite Storage',
          category: 'core',
          module_owner: 'agent',
          state: 'supported',
          permission_category: 'filesystem',
          reason: 'Cross-platform Python service active.',
          implementation_backend: 'python-cross-platform',
        },
        {
          capability_id: 'ai.local_gpu',
          display_name: 'Local AI GPU Hardware Acceleration',
          category: 'ai',
          module_owner: 'ai',
          state: 'degraded',
          permission_category: 'gpu_compute',
          reason: 'Operating in CPU inference mode.',
          implementation_backend: 'cpu-inference',
        },
      ],
    });

    render(
      <MemoryRouter>
        <CapabilitiesPage />
      </MemoryRouter>
    );

    expect(await screen.findByText('Core Agent & SQLite Storage')).toBeInTheDocument();
    expect(screen.getByText('Local AI GPU Hardware Acceleration')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('State:'), { target: { value: 'degraded' } });
    expect(screen.queryByText('Core Agent & SQLite Storage')).not.toBeInTheDocument();
    expect(screen.getByText('Local AI GPU Hardware Acceleration')).toBeInTheDocument();
  });

  it('allows changing release channel on Desktop in ReleaseInfoPage', async () => {
    systemIntelligenceService.getVersionOverview.mockResolvedValueOnce({
      manifest: { version: '1.0.0-rc.1', api_version: '1.0.0' },
      build: { packaging_mode: 'source_venv', platform_family: 'windows', architecture: 'x64' },
      migration_safety: {
        current_revision: '0016',
        head_revision: '0016',
        schema_in_sync: true,
        integrity_status: 'ok',
        safe_to_upgrade: true,
        latest_backup_filename: null,
      },
      channel_preference: { channel: 'manual', auto_check_enabled: false, require_signature: true },
    });
    systemIntelligenceService.getUpdateStatus.mockResolvedValueOnce({
      current_version: '1.0.0-rc.1',
      signature_status: 'unconfigured',
    });
    systemIntelligenceService.getReleaseNotes.mockResolvedValueOnce([
      {
        version: '1.0.0-rc.1',
        channel: 'rc',
        title: 'DevStation v1.0.0-rc.1 Foundation',
        summary: 'Centralized versioning and cross-platform foundation.',
        highlights: ['Single source of truth via version.json'],
        is_current: true,
      },
    ]);
    systemIntelligenceService.updateReleaseChannel.mockResolvedValueOnce({
      channel: 'rc',
      auto_check_enabled: false,
      allow_prerelease: true,
      require_signature: true,
    });
    systemIntelligenceService.getUpdateStatus.mockResolvedValueOnce({
      current_version: '1.0.0-rc.1',
      signature_status: 'unconfigured',
    });

    render(
      <MemoryRouter>
        <ReleaseInfoPage agentState={{ isDesktop: true }} />
      </MemoryRouter>
    );

    const select = await screen.findByLabelText('Preferred release channel');
    fireEvent.change(select, { target: { value: 'rc' } });

    await waitFor(() =>
      expect(systemIntelligenceService.updateReleaseChannel).toHaveBeenCalledWith({ channel: 'rc' })
    );
    expect(await screen.findByText(/Release channel saved as 'rc'/i)).toBeInTheDocument();
  });
});
