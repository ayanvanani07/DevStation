const { contextBridge, ipcRenderer } = require('electron');

// Strict allowlist exposed to the sandboxed React renderer.
contextBridge.exposeInMainWorld('devstationDesktop', {
  isDesktop: true,
  getAppInfo: () => ipcRenderer.invoke('devstation:app:info'),
  getAuthContext: () => ipcRenderer.invoke('devstation:agent:get-auth-context'),
  getAgentStatus: () => ipcRenderer.invoke('devstation:agent:status'),
  restartAgent: () => ipcRenderer.invoke('devstation:agent:restart'),
  getIntroPreferences: () => ipcRenderer.invoke('devstation:intro:get-preferences'),
  setIntroPreferences: (patch) => ipcRenderer.invoke('devstation:intro:set-preferences', patch),
  replayDesktopSplash: () => ipcRenderer.invoke('devstation:intro:replay-splash'),
  selectDirectory: () => ipcRenderer.invoke('devstation:dialog:select-directory'),
  selectFiles: () => ipcRenderer.invoke('devstation:dialog:select-files'),
  openExternalUrl: (url) => ipcRenderer.invoke('devstation:shell:open-external', url),
});
