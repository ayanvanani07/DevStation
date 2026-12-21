const { app, BrowserWindow } = require('electron');
const path = require('path');

const DEV_RENDERER_URL = process.env.DEVSTATION_RENDERER_URL || 'http://127.0.0.1:5173';

function isAllowedNavigation(targetUrl) {
  try {
    const parsed = new URL(targetUrl);
    if (parsed.protocol === 'file:') {
      return true;
    }
    if (!app.isPackaged && (parsed.origin === 'http://127.0.0.1:5173' || parsed.origin === 'http://localhost:5173')) {
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

function createMainWindow(projectRoot) {
  const mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 680,
    show: false,
    title: 'DevStation',
    backgroundColor: '#09090B',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
    },
  });

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  // Security: deny unexpected popups and untrusted navigations.
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (!isAllowedNavigation(url)) {
      event.preventDefault();
    }
  });

  const useBuiltBundle = app.isPackaged || process.env.DEVSTATION_USE_BUILD === 'true';
  if (useBuiltBundle) {
    const distHtml = path.join(projectRoot, 'frontend', 'dist', 'index.html');
    mainWindow.loadFile(distHtml);
  } else {
    mainWindow.loadURL(DEV_RENDERER_URL);
  }

  return mainWindow;
}

module.exports = { createMainWindow, DEV_RENDERER_URL };
