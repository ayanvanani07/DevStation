const { app, BrowserWindow, session } = require('electron');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const DEV_RENDERER_URL = process.env.DEVSTATION_RENDERER_URL || 'http://127.0.0.1:5173';
let cspConfigured = false;
let activeSplashWindow = null;

function buildSplashCspHeader() {
  return [
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
  ].join('; ');
}

function buildCspHeader(isPackaged, agentUrlOverride) {
  const rawUrl =
    agentUrlOverride ||
    `http://${process.env.DEVSTATION_HOST || '127.0.0.1'}:${process.env.DEVSTATION_PORT || 8765}`;
  let agentOrigin = rawUrl;
  let agentWsOrigin = rawUrl.replace(/^http/i, 'ws');
  try {
    const parsed = new URL(rawUrl);
    agentOrigin = parsed.origin;
    agentWsOrigin = `${parsed.protocol === 'https:' ? 'wss:' : 'ws:'}//${parsed.host}`;
  } catch {
    // Keep fallback string
  }
  const defaultOrigin = `http://${process.env.DEVSTATION_HOST || '127.0.0.1'}:${process.env.DEVSTATION_PORT || 8765}`;
  const defaultWs = defaultOrigin.replace(/^http/i, 'ws');
  const connectSources = Array.from(new Set([agentOrigin, agentWsOrigin, defaultOrigin, defaultWs])).join(' ');

  if (isPackaged) {
    return [
      "default-src 'self'",
      "script-src 'self'",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob:",
      "font-src 'self' data:",
      `connect-src 'self' ${connectSources}`,
      "object-src 'none'",
      "frame-ancestors 'none'",
      "base-uri 'self'",
    ].join('; ');
  }
  return [
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' http://127.0.0.1:5173 http://localhost:5173",
    "style-src 'self' 'unsafe-inline' http://127.0.0.1:5173 http://localhost:5173",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src 'self' ${connectSources} http://127.0.0.1:5173 ws://127.0.0.1:5173 http://localhost:5173 ws://localhost:5173`,
    "object-src 'none'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
  ].join('; ');
}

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

function configureSecurityHeaders(getAgentUrl) {
  if (cspConfigured) return;
  cspConfigured = true;
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    const isSplashResource =
      typeof details.url === 'string' &&
      (details.url.includes('/desktop/splash/') || details.url.includes('\\desktop\\splash\\'));
    const dynamicUrl = typeof getAgentUrl === 'function' ? getAgentUrl() : null;
    const cspValue = isSplashResource
      ? buildSplashCspHeader()
      : buildCspHeader(app.isPackaged, dynamicUrl);
    const responseHeaders = {
      ...details.responseHeaders,
      'Content-Security-Policy': [cspValue],
      'X-Content-Type-Options': ['nosniff'],
    };
    callback({ responseHeaders });
  });
}

function createSplashWindow(projectRoot) {
  if (activeSplashWindow && !activeSplashWindow.isDestroyed()) {
    return activeSplashWindow;
  }

  configureSecurityHeaders();
  const splashHtmlPath = path.join(projectRoot, 'desktop', 'splash', 'splash.html');
  const expectedSplashUrl = pathToFileURL(splashHtmlPath).href;
  const iconCandidate = path.join(projectRoot, 'build', 'icon.ico');

  const splashWin = new BrowserWindow({
    width: 480,
    height: 320,
    resizable: false,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    frame: false,
    center: true,
    show: false,
    title: 'Starting DevStation',
    backgroundColor: '#09090B',
    autoHideMenuBar: true,
    ...(fs.existsSync(iconCandidate) ? { icon: iconCandidate } : {}),
    webPreferences: {
      preload: path.join(__dirname, '../preload/splashPreload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      webviewTag: false,
    },
  });

  splashWin.once('ready-to-show', () => {
    if (!splashWin.isDestroyed()) {
      splashWin.show();
    }
  });

  splashWin.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  splashWin.webContents.on('will-navigate', (event, targetUrl) => {
    if (targetUrl !== expectedSplashUrl) {
      event.preventDefault();
    }
  });

  splashWin.on('closed', () => {
    if (activeSplashWindow === splashWin) {
      activeSplashWindow = null;
    }
  });

  activeSplashWindow = splashWin;
  splashWin.loadFile(splashHtmlPath);
  return splashWin;
}

function createMainWindow(projectRoot, getAgentUrl, options = {}) {
  const { autoShow = true } = options || {};
  configureSecurityHeaders(getAgentUrl);

  const iconCandidate = path.join(projectRoot, 'build', 'icon.ico');
  const mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 680,
    show: false,
    title: 'DevStation',
    backgroundColor: '#09090B',
    autoHideMenuBar: true,
    ...(fs.existsSync(iconCandidate) ? { icon: iconCandidate } : {}),
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      webviewTag: false,
    },
  });

  if (autoShow) {
    mainWindow.once('ready-to-show', () => {
      mainWindow.show();
    });
  }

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

module.exports = {
  createMainWindow,
  createSplashWindow,
  DEV_RENDERER_URL,
  isAllowedNavigation,
  buildCspHeader,
  buildSplashCspHeader,
};
