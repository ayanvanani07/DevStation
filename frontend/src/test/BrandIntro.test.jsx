import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  BrandIntro,
  WebsiteIntroCoordinator,
  clearWebIntroSessionFlag,
  triggerIntroReplay,
  writeIntroPreferences,
} from '../components/intro';
import { DevStationMotionProvider } from '../motion';
import { MOTION_STORAGE_KEY } from '../motion/reducedMotion';
import { SettingsPage } from '../pages/Settings/SettingsPage';

vi.mock('../services/securityService', () => ({
  securityService: {
    listScopes: vi.fn().mockResolvedValue([]),
    getSession: vi.fn(),
    initiatePairing: vi.fn(),
    listPendingPairings: vi.fn().mockResolvedValue([]),
    approvePairing: vi.fn(),
    rejectPairing: vi.fn(),
    requestWebPairing: vi.fn(),
    pollPairingStatus: vi.fn(),
    exchangeWebPairing: vi.fn(),
    logoutPairedSession: vi.fn(),
    listDevices: vi.fn().mockResolvedValue([]),
    updateDeviceScopes: vi.fn(),
    revokeDevice: vi.fn(),
    getNetworkSettings: vi.fn().mockResolvedValue({ allowed_web_origins: [] }),
    updateNetworkSettings: vi.fn(),
    listBackups: vi.fn().mockResolvedValue([]),
    createBackup: vi.fn(),
    verifyBackup: vi.fn(),
    restoreBackup: vi.fn(),
    checkIntegrity: vi.fn().mockResolvedValue({ integrity_check: 'ok', schema_version: '0016' }),
    getDiagnostics: vi.fn().mockResolvedValue(null),
    checkUpdates: vi.fn().mockResolvedValue(null),
  },
}));

describe('DevStation Branded Intro, Splash & Startup Animation System', () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    clearWebIntroSessionFlag();
    delete window.devstationDesktop;
  });

  afterEach(() => {
    vi.useRealTimers();
    delete window.devstationDesktop;
  });

  it('shows website intro once per session, does not repeat on navigation, and preserves direct route access', async () => {
    const first = render(
      <MemoryRouter initialEntries={['/projects']}>
        <DevStationMotionProvider>
          <WebsiteIntroCoordinator
            agentState={{ status: 'connected', retry: vi.fn() }}
            minRevealMs={50}
          />
          <Routes>
            <Route path="/projects" element={<div>Projects Direct Content</div>} />
          </Routes>
        </DevStationMotionProvider>
      </MemoryRouter>
    );

    expect(screen.getByText('DEVSTATION')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
    expect(screen.getByText('Projects Direct Content')).toBeInTheDocument();

    await waitFor(
      () => expect(screen.queryByRole('progressbar')).not.toBeInTheDocument(),
      { timeout: 1500 }
    );
    expect(window.sessionStorage.getItem('devstation.intro.web_session_seen')).toBe('1');
    first.unmount();

    // Subsequent route access inside same browser session must NOT repeat intro
    render(
      <MemoryRouter initialEntries={['/git']}>
        <DevStationMotionProvider>
          <WebsiteIntroCoordinator
            agentState={{ status: 'connected', retry: vi.fn() }}
            minRevealMs={50}
          />
          <Routes>
            <Route path="/git" element={<div>Git Route Content</div>} />
          </Routes>
        </DevStationMotionProvider>
      </MemoryRouter>
    );
    expect(screen.queryByText('DEVSTATION')).not.toBeInTheDocument();
    expect(screen.getByText('Git Route Content')).toBeInTheDocument();
  });

  it('respects user disabling website intro and Escape/Skip immediate dismissal', () => {
    writeIntroPreferences({ showWebsiteIntro: false });
    const { unmount } = render(
      <DevStationMotionProvider>
        <WebsiteIntroCoordinator agentState={{ status: 'connected' }} />
      </DevStationMotionProvider>
    );
    expect(screen.queryByText('DEVSTATION')).not.toBeInTheDocument();
    unmount();

    const onDismiss = vi.fn();
    render(
      <DevStationMotionProvider>
        <BrandIntro visible statusLabel="Loading" onDismiss={onDismiss} />
      </DevStationMotionProvider>
    );
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });

  it('handles slow startup timeout and failure error with Retry & Enter Workspace', async () => {
    vi.useFakeTimers();
    const retry = vi.fn();
    let shouldFail = true;
    const onReadinessCheck = vi.fn(() => {
      if (shouldFail) {
        return new Promise(() => {});
      }
      return Promise.resolve();
    });

    render(
      <DevStationMotionProvider>
        <WebsiteIntroCoordinator
          agentState={{ status: 'loading', retry }}
          onReadinessCheck={onReadinessCheck}
          readinessTimeoutMs={200}
          minRevealMs={40}
        />
      </DevStationMotionProvider>
    );

    expect(screen.getByText(/Verifying web workspace readiness/i)).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(250);
    });

    expect(screen.getByRole('alert')).toHaveTextContent(/taking longer than expected/i);

    shouldFail = false;
    fireEvent.click(screen.getByRole('button', { name: /Retry Connection/i }));
    expect(retry).toHaveBeenCalledTimes(1);

    await act(async () => {
      await Promise.resolve();
      vi.advanceTimersByTime(100);
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    // Direct IntroErrorState via BrandIntro allows user to Enter Workspace immediately
    const onContinue = vi.fn();
    render(
      <DevStationMotionProvider>
        <BrandIntro
          visible
          error="Agent unreachable during startup"
          onRetry={vi.fn()}
          onContinue={onContinue}
        />
      </DevStationMotionProvider>
    );
    fireEvent.click(screen.getByRole('button', { name: /Enter Workspace/i }));
    expect(onContinue).toHaveBeenCalledTimes(1);
  });

  it('respects global reduced motion and Settings Intro controls including Replay', async () => {
    window.localStorage.setItem(MOTION_STORAGE_KEY, 'reduced');
    const replaySpy = vi.fn().mockResolvedValue({ replayed: true });
    const setDesktopPrefs = vi.fn().mockResolvedValue({});
    window.devstationDesktop = {
      isDesktop: true,
      getIntroPreferences: vi.fn().mockResolvedValue({
        showDesktopSplash: true,
        showWebsiteIntro: true,
        reduceIntroAnimations: false,
        disableDecorativeAnimations: false,
      }),
      setIntroPreferences: setDesktopPrefs,
      replayDesktopSplash: replaySpy,
    };

    render(
      <MemoryRouter>
        <DevStationMotionProvider>
          <WebsiteIntroCoordinator agentState={{ status: 'connected' }} />
          <SettingsPage agentState={{ isDesktop: true, retry: vi.fn() }} />
        </DevStationMotionProvider>
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole('tab', { name: /Motion & Accessibility/i }));
    expect(await screen.findByText('Intro Experience & Startup Splash')).toBeInTheDocument();

    const desktopToggle = screen.getByLabelText(/Show intro on desktop startup/i);
    fireEvent.click(desktopToggle);
    expect(setDesktopPrefs).toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: /Preview Desktop Splash/i }));
    expect(replaySpy).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /Replay Intro/i }));
    expect(await screen.findByText('Replaying DevStation introduction')).toBeInTheDocument();

    // Ensure triggerIntroReplay works cleanly on direct call
    act(() => {
      triggerIntroReplay();
    });
  });
});
