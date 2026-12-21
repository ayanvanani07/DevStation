const { contextBridge, ipcRenderer } = require('electron');

// Strict allowlist exposed to the sandboxed React renderer.
contextBridge.exposeInMainWorld('devstationDesktop', {
  isDesktop: true,
  getAppInfo: () => ipcRenderer.invoke('devstation:app:info'),
  getAgentStatus: () => ipcRenderer.invoke('devstation:agent:status'),
  restartAgent: () => ipcRenderer.invoke('devstation:agent:restart'),
  selectDirectory: () => ipcRenderer.invoke('devstation:dialog:select-directory'),
  openExternalUrl: (url) => ipcRenderer.invoke('devstation:shell:open-external', url),
});
