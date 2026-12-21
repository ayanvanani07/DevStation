const { app, ipcMain } = require('electron');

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
}

module.exports = { registerIpcHandlers };
