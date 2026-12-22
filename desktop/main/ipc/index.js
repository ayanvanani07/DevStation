const { app, BrowserWindow, dialog, ipcMain, shell } = require('electron');

function registerIpcHandlers(agentManager) {
  ipcMain.handle('devstation:app:info', () => ({
    name: app.getName() || 'DevStation',
    version: app.getVersion() || '1.0.0-rc.1',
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
