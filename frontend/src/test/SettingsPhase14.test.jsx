import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { SettingsPage } from '../pages/Settings/SettingsPage';
import { securityService } from '../services/securityService';

vi.mock('../services/securityService', () => ({
  securityService: {
    listScopes: vi.fn(),
    getSession: vi.fn(),
    initiatePairing: vi.fn(),
    listPendingPairings: vi.fn(),
    approvePairing: vi.fn(),
    rejectPairing: vi.fn(),
    requestWebPairing: vi.fn(),
    pollPairingStatus: vi.fn(),
    exchangeWebPairing: vi.fn(),
    logoutPairedSession: vi.fn(),
    listDevices: vi.fn(),
    updateDeviceScopes: vi.fn(),
    revokeDevice: vi.fn(),
    getNetworkSettings: vi.fn(),
    updateNetworkSettings: vi.fn(),
    listBackups: vi.fn(),
    createBackup: vi.fn(),
    verifyBackup: vi.fn(),
    restoreBackup: vi.fn(),
    checkIntegrity: vi.fn(),
    getDiagnostics: vi.fn(),
    checkUpdates: vi.fn(),
  },
}));

describe('Phase 14 Web Pairing, Backups, Security, Diagnostics & ErrorBoundary', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    securityService.listScopes.mockResolvedValue([
      { scope: 'system.read', label: 'System Read', description: 'Read metrics', risk_level: 'read' },
      { scope: 'projects.read', label: 'Projects Read', description: 'Read projects', risk_level: 'read' },
    ]);
  });

  it('renders Desktop SettingsPage with pairing initiation, approval, revocation, and backup restore confirm', async () => {
    securityService.listPendingPairings.mockResolvedValue([
      {
        challenge_id: 'ch-1',
        status: 'awaiting_approval',
        device_name: 'Edge Web Client',
        client_origin: 'http://127.0.0.1:4173',
        requested_scopes: ['system.read'],
        expires_at: '2026-12-22T20:00:00Z',
      },
    ]);
    securityService.listDevices.mockResolvedValue([
      {
        id: 1,
        device_id: 'dev-1',
        device_name: 'Chrome Browser',
        client_origin: 'http://127.0.0.1:5173',
        allowed_scopes: ['system.read'],
        status: 'active',
        paired_at: '2026-12-22T19:00:00Z',
      },
    ]);
    securityService.getNetworkSettings.mockResolvedValue({
      bind_host: '127.0.0.1',
      port: 8765,
      lan_enabled: false,
      require_auth: false,
      allowed_web_origins: ['http://127.0.0.1:5173'],
      agent_version: '0.2.0',
      tls_note: 'Loopback-only default.',
    });
    securityService.listBackups.mockResolvedValue([
      {
        id: 5,
        filename: 'devstation-backup-001.db',
        size_bytes: 65536,
        schema_version: '0011',
        integrity_status: 'ok',
        created_at: '2026-12-22T19:00:00Z',
      },
    ]);
    securityService.checkIntegrity.mockResolvedValue({ ok: true, integrity_check: 'ok', schema_version: '0011' });
    securityService.getDiagnostics.mockResolvedValue({
      app_version: '0.2.0',
      agent_version: '0.2.0',
      api_version: '1.0.0',
      schema_version: '0011',
      os_platform: 'Windows-11',
      python_version: '3.13.13',
      websocket_clients: 1,
      paired_devices_active: 1,
      recent_log_lines: ['INFO Agent started cleanly'],
    });
    securityService.checkUpdates.mockResolvedValue({
      current_version: '0.2.0',
      update_channel: 'manual',
      update_server_configured: false,
      message: 'Running DevStation v0.2.0 (manual release verification mode).',
      manual_upgrade_steps: ['1. Backup first.'],
    });
    securityService.initiatePairing.mockResolvedValueOnce({
      challenge_id: 'ch-new',
      pairing_code: 'ABCD-2345',
      expires_at: '2026-12-22T20:05:00Z',
      expires_in_seconds: 180,
    });
    securityService.approvePairing.mockResolvedValueOnce({ challenge_id: 'ch-1', status: 'approved' });
    securityService.revokeDevice.mockResolvedValueOnce({ device_id: 'dev-1', status: 'revoked' });
    securityService.restoreBackup.mockResolvedValueOnce({
      restored_from: 'devstation-backup-001.db',
      recovery_backup_filename: 'pre-restore-safety.db',
      message: 'Restored database cleanly.',
    });

    render(
      <MemoryRouter>
        <SettingsPage agentState={{ isDesktop: true, retry: vi.fn() }} />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText('Edge Web Client')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /generate pairing code/i }));
    await waitFor(() => expect(screen.getByText('ABCD-2345')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /^approve$/i }));
    await waitFor(() => expect(securityService.approvePairing).toHaveBeenCalledWith('ch-1', ['system.read']));

    fireEvent.click(screen.getByRole('button', { name: /^revoke$/i }));
    expect(screen.getByText(/Revoke Paired Device/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /revoke device/i }));
    await waitFor(() => expect(securityService.revokeDevice).toHaveBeenCalledWith('dev-1'));
    await waitFor(() =>
      expect(screen.queryByText(/Revoke Paired Device/i)).not.toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole('tab', { name: /database backups/i }));
    await waitFor(() => expect(screen.getByText('devstation-backup-001.db')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /^restore$/i }));
    expect(screen.getByText(/Restore Database Backup/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /confirm restore/i }));
    await waitFor(() => expect(securityService.restoreBackup).toHaveBeenCalledWith(5, true));
  });

  it('renders Web Browser pairing flow cleanly and recovers via ErrorBoundary', async () => {
    securityService.requestWebPairing.mockResolvedValueOnce({
      challenge_id: 'ch-web',
      claim_secret: 'sec-123',
      status: 'awaiting_approval',
    });

    render(
      <MemoryRouter>
        <SettingsPage agentState={{ isDesktop: false, retry: vi.fn() }} />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByLabelText(/Desktop Pairing Code/i)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText(/Desktop Pairing Code/i), { target: { value: 'WXYZ-9876' } });
    fireEvent.click(screen.getByRole('button', { name: /request pairing/i }));

    await waitFor(() => expect(securityService.requestWebPairing).toHaveBeenCalled());
    expect(screen.getByRole('button', { name: /check desktop approval/i })).toBeInTheDocument();

    const Bomb = () => {
      throw new Error('Synthetic UI crash');
    };
    const errSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <Bomb />
      </ErrorBoundary>
    );
    expect(screen.getByText(/DevStation Interface Recovery/i)).toBeInTheDocument();
    expect(screen.getByText('Synthetic UI crash')).toBeInTheDocument();
    errSpy.mockRestore();
  });
});
