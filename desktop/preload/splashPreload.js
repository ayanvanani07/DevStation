const { contextBridge, ipcRenderer } = require('electron');

// Ultra-minimal sandboxed bridge dedicated strictly to the startup splash window.
contextBridge.exposeInMainWorld('devstationSplash', {
  getInitialState: () => ipcRenderer.invoke('devstation:splash:get-state'),
  retryStartup: () => ipcRenderer.invoke('devstation:splash:retry'),
  continueAnyway: () => ipcRenderer.invoke('devstation:splash:continue'),
  quitApp: () => ipcRenderer.invoke('devstation:splash:quit'),
  onStatus: (callback) => {
    if (typeof callback !== 'function') return () => {};
    const listener = (_event, payload) => {
      callback(payload);
    };
    ipcRenderer.on('devstation:splash:status', listener);
    return () => ipcRenderer.removeListener('devstation:splash:status', listener);
  },
});
