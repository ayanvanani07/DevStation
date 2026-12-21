const { app, BrowserWindow, dialog, ipcMain } = require('electron');

function registerIpcHandlers(agentManager) {
  ipcMain.handle('devstation:app:info', () => ({
    name: app.getName() || 'DevStation',
    version: app.getVersion() || '0.1.0',
    platform: process.platform,
    arch: process.arch,
    electronVersion: process.versions.electron,
    isPackaged: app.isPackaged,
    agentUrl: agentManager.getUrl(),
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
}

module.exports = { registerIpcHandlers };
