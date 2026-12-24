const { app, BrowserWindow, nativeTheme } = require('electron');
const path = require('path');

const { AgentManager } = require('./agentManager');
const { loadIntroPreferences, saveIntroPreferences } = require('./introPrefs');
const { registerIpcHandlers } = require('./ipc');
const { createMainWindow, createSplashWindow } = require('./window');

const PROJECT_ROOT = path.resolve(__dirname, '../..');
const STARTUP_TIMEOUT_MS = 18000;

let mainWindow = null;
let splashWindow = null;
let hasFinishedStartup = false;
let splashDismissedByUser = false;
let rendererReady = false;
let currentSplashState = null;

const agentManager = new AgentManager(PROJECT_ROOT);

process.on('uncaughtException', (error) => {
  console.error('[desktop] Uncaught exception:', error);
});

process.on('unhandledRejection', (reason) => {
  console.error('[desktop] Unhandled rejection:', reason);
});

function buildSplashStatus(patch) {
  const prefs = loadIntroPreferences(app.getPath('userData'));
  const osReduced = Boolean(nativeTheme && nativeTheme.prefersReducedMotion);
  currentSplashState = {
    version: app.getVersion() || '1.0.0-rc.2',
    stage: 'booting',
    label: 'Initializing desktop runtime...',
    detail: 'Preparing DevStation workspace & local agent',
    error: null,
    canRetry: true,
    canContinue: true,
    reduceAnimations: Boolean(prefs.reduceIntroAnimations || osReduced),
    disableDecorative: Boolean(prefs.disableDecorativeAnimations),
    ...(currentSplashState || {}),
    ...(patch || {}),
  };
  return currentSplashState;
}

function pushSplashState(patch) {
  const next = buildSplashStatus(patch);
  if (splashWindow && !splashWindow.isDestroyed()) {
    try {
      splashWindow.webContents.send('devstation:splash:status', next);
    } catch {
      // Ignore send errors if splash is closing
    }
  }
  return next;
}

function revealMainWindowAndCloseSplash(delayExitMs = 160) {
  hasFinishedStartup = true;
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (!mainWindow.isVisible()) {
      mainWindow.show();
    }
    mainWindow.focus();
  }
  if (splashWindow && !splashWindow.isDestroyed()) {
    pushSplashState({ stage: 'exiting' });
    setTimeout(() => {
      if (splashWindow && !splashWindow.isDestroyed()) {
        splashWindow.close();
      }
      splashWindow = null;
    }, delayExitMs);
  }
}

function waitForMainRenderer(win) {
  if (!win || win.isDestroyed()) {
    return Promise.resolve(false);
  }
  if (!win.webContents.isLoading()) {
    rendererReady = true;
    return Promise.resolve(true);
  }
  return new Promise((resolve) => {
    let settled = false;
    const finish = (ok) => {
      if (settled) return;
      settled = true;
      rendererReady = Boolean(ok);
      resolve(Boolean(ok));
    };
    win.once('ready-to-show', () => finish(true));
    win.webContents.once('did-finish-load', () => finish(true));
    win.webContents.once('did-fail-load', (_e, code, desc) => {
      console.warn(`[desktop] Main renderer load notice (${code}): ${desc}`);
      finish(false);
    });
    setTimeout(() => finish(true), 8000);
  });
}

async function runStartupReadiness({ isRetry = false } = {}) {
  const prefs = loadIntroPreferences(app.getPath('userData'));
  const osReduced = Boolean(nativeTheme && nativeTheme.prefersReducedMotion);
  const effectiveReduced = Boolean(prefs.reduceIntroAnimations || osReduced);
  const splashStartedAt = Date.now();
  splashDismissedByUser = false;

  pushSplashState({
    stage: 'booting',
    label: isRetry ? 'Retrying local DevStation Agent...' : 'Starting local DevStation Agent...',
    detail: 'Verifying local FastAPI health & IPC bridge',
    error: null,
  });

  const rendererPromise = waitForMainRenderer(mainWindow).then((ok) => {
    if (ok && splashWindow && !splashWindow.isDestroyed()) {
      pushSplashState({
        label: 'Workbench interface loaded',
        detail: 'Waiting for local DevStation Agent health confirmation...',
      });
    }
    return ok;
  });

  const agentPromise = Promise.race([
    isRetry ? agentManager.restart() : agentManager.ensureStarted(),
    new Promise((resolve) =>
      setTimeout(
        () =>
          resolve({
            started: false,
            timedOut: true,
            error: `Startup check timed out after ${Math.round(STARTUP_TIMEOUT_MS / 1000)}s waiting for local agent readiness.`,
          }),
        STARTUP_TIMEOUT_MS
      )
    ),
  ]);

  const [renderOk, agentResult] = await Promise.all([rendererPromise, agentPromise]);
  if (splashDismissedByUser) {
    return;
  }

  if (!agentResult || !agentResult.started) {
    const errMsg =
      agentResult?.error ||
      'Local DevStation Agent failed to initialize. You can retry or continue into the workspace to inspect diagnostics.';
    if (!splashWindow || splashWindow.isDestroyed()) {
      // Splash disabled: surface main window cleanly so user sees real diagnostics banner
      revealMainWindowAndCloseSplash(0);
      return;
    }
    pushSplashState({
      stage: 'error',
      label: agentResult?.timedOut ? 'Agent Startup Timed Out' : 'Local Agent Unavailable',
      detail: 'DevStation did not falsely mark services ready.',
      error: errMsg,
      canRetry: true,
      canContinue: true,
    });
    return;
  }

  if (!renderOk) {
    pushSplashState({
      stage: 'error',
      label: 'Interface Load Interrupted',
      detail: 'The desktop renderer reported an initialization error.',
      error: 'Unable to load the DevStation renderer cleanly.',
      canRetry: false,
      canContinue: true,
    });
    return;
  }

  pushSplashState({
    stage: 'ready',
    label: 'DevStation ready',
    detail: 'All startup services verified cleanly',
    error: null,
  });

  // Never add long artificial delays; ensure crisp visual settle only if elapsed < minRevealMs
  const minRevealMs = effectiveReduced ? 100 : 650;
  const elapsed = Date.now() - splashStartedAt;
  const remaining = Math.max(0, minRevealMs - elapsed);
  setTimeout(() => {
    if (!splashDismissedByUser) {
      revealMainWindowAndCloseSplash(effectiveReduced ? 20 : 180);
    }
  }, remaining);
}

function replayDesktopSplash() {
  const prefs = loadIntroPreferences(app.getPath('userData'));
  const osReduced = Boolean(nativeTheme && nativeTheme.prefersReducedMotion);
  const effectiveReduced = Boolean(prefs.reduceIntroAnimations || osReduced);

  if (splashWindow && !splashWindow.isDestroyed()) {
    splashWindow.focus();
    return { replayed: true, alreadyOpen: true };
  }

  splashWindow = createSplashWindow(PROJECT_ROOT);
  splashWindow.on('closed', () => {
    splashWindow = null;
  });
  pushSplashState({
    stage: 'booting',
    label: 'DevStation Startup Preview',
    detail: 'Replaying native Electron splash presentation',
    error: null,
    reduceAnimations: effectiveReduced,
    disableDecorative: Boolean(prefs.disableDecorativeAnimations),
  });

  setTimeout(() => {
    pushSplashState({
      stage: 'ready',
      label: 'DevStation ready',
      detail: 'Local workspace & agent active',
    });
    setTimeout(() => {
      if (splashWindow && !splashWindow.isDestroyed()) {
        pushSplashState({ stage: 'exiting' });
        setTimeout(() => {
          if (splashWindow && !splashWindow.isDestroyed()) {
            splashWindow.close();
          }
          splashWindow = null;
          if (mainWindow && !mainWindow.isDestroyed()) {
            mainWindow.focus();
          }
        }, effectiveReduced ? 20 : 180);
      }
    }, effectiveReduced ? 350 : 900);
  }, effectiveReduced ? 250 : 750);

  return { replayed: true, alreadyOpen: false };
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      if (mainWindow.isMinimized()) {
        mainWindow.restore();
      }
      if (!mainWindow.isVisible() && splashWindow && !splashWindow.isDestroyed()) {
        splashWindow.focus();
        return;
      }
      mainWindow.show();
      mainWindow.focus();
    }
  });

  app.whenReady().then(() => {
    app.setName('DevStation');
    const userDataDir = app.getPath('userData');
    const prefs = loadIntroPreferences(userDataDir);

    registerIpcHandlers(agentManager, {
      getPreferences: () => loadIntroPreferences(userDataDir),
      setPreferences: (patch) => saveIntroPreferences(userDataDir, patch),
      replaySplash: () => replayDesktopSplash(),
      getSplashState: () => buildSplashStatus(),
      retrySplashStartup: () => runStartupReadiness({ isRetry: true }),
      continueFromSplash: () => {
        splashDismissedByUser = true;
        revealMainWindowAndCloseSplash(80);
        return { continued: true };
      },
      quitFromSplash: () => {
        splashDismissedByUser = true;
        app.quit();
        return { quitting: true };
      },
    });

    const showSplashOnBoot = Boolean(prefs.showDesktopSplash) && !hasFinishedStartup;
    if (showSplashOnBoot) {
      splashWindow = createSplashWindow(PROJECT_ROOT);
      splashWindow.on('closed', () => {
        splashWindow = null;
        if (!hasFinishedStartup && !splashDismissedByUser && mainWindow && !mainWindow.isDestroyed()) {
          // If user closed splash early via OS shortcut, reveal main window cleanly
          hasFinishedStartup = true;
          mainWindow.show();
        }
      });
    }

    mainWindow = createMainWindow(PROJECT_ROOT, () => agentManager.getUrl(), {
      autoShow: !showSplashOnBoot,
    });
    mainWindow.on('closed', () => {
      mainWindow = null;
    });

    runStartupReadiness({ isRetry: false }).catch((err) => {
      console.warn('[desktop] Unexpected error during desktop startup:', err);
      revealMainWindowAndCloseSplash(0);
    });

    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) {
        mainWindow = createMainWindow(PROJECT_ROOT, () => agentManager.getUrl(), {
          autoShow: true,
        });
      }
    });
  });

  let shuttingDown = false;
  app.on('before-quit', async (event) => {
    if (!shuttingDown) {
      shuttingDown = true;
      event.preventDefault();
      await agentManager.stop();
      app.exit(0);
    }
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') {
      app.quit();
    }
  });
}
