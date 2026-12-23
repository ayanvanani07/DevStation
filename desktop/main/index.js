const { app, BrowserWindow } = require('electron');
const path = require('path');

const { AgentManager } = require('./agentManager');
const { registerIpcHandlers } = require('./ipc');
const { createMainWindow } = require('./window');

const PROJECT_ROOT = path.resolve(__dirname, '../..');

let mainWindow = null;
const agentManager = new AgentManager(PROJECT_ROOT);

process.on('uncaughtException', (error) => {
  console.error('[desktop] Uncaught exception:', error);
});

process.on('unhandledRejection', (reason) => {
  console.error('[desktop] Unhandled rejection:', reason);
});

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) {
        mainWindow.restore();
      }
      mainWindow.focus();
    }
  });

  app.whenReady().then(() => {
    app.setName('DevStation');
    registerIpcHandlers(agentManager);

    // Performance: Show the desktop window shell immediately while starting the local
    // FastAPI agent concurrently so cold boot renders usable feedback instead of blocking.
    mainWindow = createMainWindow(PROJECT_ROOT, () => agentManager.getUrl());
    mainWindow.on('closed', () => {
      mainWindow = null;
    });

    agentManager
      .ensureStarted()
      .then((agentStartResult) => {
        if (!agentStartResult.started) {
          console.warn('[desktop] Agent did not become ready during startup:', agentStartResult.error);
        }
      })
      .catch((err) => {
        console.warn('[desktop] Unexpected error starting local agent:', err);
      });

    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) {
        mainWindow = createMainWindow(PROJECT_ROOT, () => agentManager.getUrl());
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
