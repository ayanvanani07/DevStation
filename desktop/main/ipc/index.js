const fs = require('fs');
const path = require('path');
const { app, BrowserWindow, dialog, ipcMain, shell } = require('electron');
const { loadIntroPreferences, saveIntroPreferences } = require('../introPrefs');

function readRootManifestVersion() {
  try {
    const manifestPath = path.resolve(__dirname, '..', '..', '..', 'version.json');
    if (fs.existsSync(manifestPath)) {
      return JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    }
  } catch {
    // Non-fatal fallback
  }
  return {};
}

function registerIpcHandlers(agentManager, introHandlers = {}) {
  const manifest = readRootManifestVersion();
  ipcMain.handle('devstation:app:info', () => ({
    name: app.getName() || 'DevStation',
    version: app.getVersion() || manifest.version || '1.0.0-rc.1',
    apiVersion: manifest.apiVersion || '1.0.0',
    schemaVersion: manifest.schemaVersion || '0016',
    platform: process.platform,
    arch: process.arch,
    electronVersion: process.versions.electron,
    isPackaged: app.isPackaged,
    agentUrl: agentManager.getUrl(),
  }));

  ipcMain.handle('devstation:agent:get-auth-context', () => ({
    mode: 'desktop',
    token: agentManager.getDesktopToken(),
  }));

  ipcMain.handle('devstation:agent:status', async () => {
    return agentManager.getStatus();
  });

  ipcMain.handle('devstation:agent:restart', async () => {
    return agentManager.restart();
  });

  ipcMain.handle('devstation:intro:get-preferences', () => {
    if (typeof introHandlers.getPreferences === 'function') {
      return introHandlers.getPreferences();
    }
    return loadIntroPreferences(app.getPath('userData'));
  });

  ipcMain.handle('devstation:intro:set-preferences', (_event, patch) => {
    if (typeof introHandlers.setPreferences === 'function') {
      return introHandlers.setPreferences(patch);
    }
    return saveIntroPreferences(app.getPath('userData'), patch);
  });

  ipcMain.handle('devstation:intro:replay-splash', () => {
    if (typeof introHandlers.replaySplash === 'function') {
      return introHandlers.replaySplash();
    }
    return { replayed: false, reason: 'Replay handler unavailable.' };
  });

  ipcMain.handle('devstation:splash:get-state', () => {
    if (typeof introHandlers.getSplashState === 'function') {
      return introHandlers.getSplashState();
    }
    return { stage: 'booting', label: 'Starting DevStation...', detail: '' };
  });

  ipcMain.handle('devstation:splash:retry', async () => {
    if (typeof introHandlers.retrySplashStartup === 'function') {
      await introHandlers.retrySplashStartup();
      return { retried: true };
    }
    return agentManager.restart();
  });

  ipcMain.handle('devstation:splash:continue', () => {
    if (typeof introHandlers.continueFromSplash === 'function') {
      return introHandlers.continueFromSplash();
    }
    return { continued: true };
  });

  ipcMain.handle('devstation:splash:quit', () => {
    if (typeof introHandlers.quitFromSplash === 'function') {
      return introHandlers.quitFromSplash();
    }
    app.quit();
    return { quitting: true };
  });

  ipcMain.handle('devstation:dialog:select-directory', async () => {
    const parentWindow = BrowserWindow.getFocusedWindow() || BrowserWindow.getAllWindows()[0];
    const result = await dialog.showOpenDialog(parentWindow, {
      title: 'Select Project Directory',
      properties: ['openDirectory'],
    });
    return {
      canceled: result.canceled,
      path: !result.canceled && result.filePaths.length > 0 ? result.filePaths[0] : null,
    };
  });

  ipcMain.handle('devstation:dialog:select-files', async () => {
    const parentWindow = BrowserWindow.getFocusedWindow() || BrowserWindow.getAllWindows()[0];
    const result = await dialog.showOpenDialog(parentWindow, {
      title: 'Select Attachment Files',
      properties: ['openFile', 'multiSelections'],
    });
    return {
      canceled: result.canceled,
      paths: !result.canceled ? result.filePaths : [],
    };
  });

  ipcMain.handle('devstation:shell:open-external', async (_event, targetUrl) => {
    try {
      const parsed = new URL(String(targetUrl || ''));
      if (parsed.protocol !== 'https:') {
        throw new Error('Only HTTPS documentation links are allowed.');
      }
      await shell.openExternal(parsed.toString());
      return { opened: true };
    } catch (err) {
      return { opened: false, error: err instanceof Error ? err.message : 'Invalid URL' };
    }
  });
}

module.exports = { registerIpcHandlers };
