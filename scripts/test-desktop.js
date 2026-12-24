/**
 * Desktop shell security, IPC allowlist, CSP builder, port conflict fallback, and log redaction verification script.
 */
const assert = require('assert');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');

const ipcHandlers = {};
class MockBrowserWindow {
  constructor(opts) {
    this.opts = opts;
    this._destroyed = false;
    this._handlers = {};
    this.webContents = {
      setWindowOpenHandler: () => {},
      on: () => {},
      once: () => {},
      send: () => {},
      isLoading: () => false,
    };
  }
  once(ev, fn) {
    this._handlers[ev] = fn;
  }
  on(ev, fn) {
    this._handlers[ev] = fn;
  }
  loadFile() {}
  loadURL() {}
  isDestroyed() {
    return this._destroyed;
  }
  close() {
    this._destroyed = true;
    if (this._handlers.closed) this._handlers.closed();
  }
  show() {}
  focus() {}
}
const mockElectron = {
  app: {
    isPackaged: true,
    getName: () => 'DevStation',
    getVersion: () => '1.0.0-rc.1',
    getPath: () => os.tmpdir(),
    requestSingleInstanceLock: () => false,
    setName: () => {},
    on: () => {},
    whenReady: async () => {},
    quit: () => {},
    exit: () => {},
  },
  BrowserWindow: MockBrowserWindow,
  dialog: { showOpenDialog: async () => ({ canceled: true, filePaths: [] }) },
  ipcMain: {
    handle: (channel, fn) => {
      ipcHandlers[channel] = fn;
    },
    _handlers: ipcHandlers,
  },
  nativeTheme: { prefersReducedMotion: false },
  shell: { openExternal: async () => {} },
  session: { defaultSession: { webRequest: { onHeadersReceived: () => {} } } },
};

// Mock Electron core APIs minimally to unit-test security guards in desktop/main
const Module = require('module');
const origLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === 'electron') {
    return mockElectron;
  }
  return origLoad.apply(this, arguments);
};

const {
  buildCspHeader,
  buildSplashCspHeader,
  createSplashWindow,
  isAllowedNavigation,
} = require('../desktop/main/window');
const { loadIntroPreferences, saveIntroPreferences } = require('../desktop/main/introPrefs');
const { registerIpcHandlers } = require('../desktop/main/ipc');
const { AgentManager, redactDesktopLog } = require('../desktop/main/agentManager');

async function runChecks() {
  // 1. Verify CSP rules deny unsafe objects/frames, disallow unsafe-eval, and track dynamic agent port
  const prodCsp = buildCspHeader(true, 'http://127.0.0.1:54321');
  assert(prodCsp.includes("object-src 'none'"), 'Packaged CSP must block plugins/objects');
  assert(prodCsp.includes("frame-ancestors 'none'"), 'Packaged CSP must block framing');
  assert(!prodCsp.includes("'unsafe-eval'"), 'Packaged CSP must not allow unsafe-eval');
  assert(prodCsp.includes('http://127.0.0.1:54321'), 'Packaged CSP must allow active dynamic loopback port');
  assert(prodCsp.includes('ws://127.0.0.1:54321'), 'Packaged CSP must allow WebSocket on active loopback port');

  // 2. Verify navigation guard rejects arbitrary HTTP(S) external origins in packaged mode
  assert.strictEqual(isAllowedNavigation('file:///C:/Program%20Files/DevStation/index.html'), true);
  assert.strictEqual(isAllowedNavigation('http://127.0.0.1:5173/'), false);
  assert.strictEqual(isAllowedNavigation('https://untrusted.example/'), false);

  // 3. Verify AgentManager generates cryptographically strong per-launch desktop token
  const mgr = new AgentManager(path.resolve(__dirname, '..'));
  assert.strictEqual(mgr.getDesktopToken().length, 64, 'Desktop token must be 32-byte hex');

  // 4. Verify AgentManager.probeHealth rejects non-DevStation HTTP servers on loopback
  const fakeServer = http.createServer((_req, res) => {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ service: 'UnrelatedApp', status: 'ok' }));
  });
  await new Promise((resolve) => fakeServer.listen(0, '127.0.0.1', resolve));
  const fakePort = fakeServer.address().port;
  try {
    const falselyMatched = await mgr.probeHealth(1000, fakePort);
    assert.strictEqual(falselyMatched, false, 'probeHealth must reject non-DevStation processes');
    const portFree = await mgr.isPortAvailable(fakePort);
    assert.strictEqual(portFree, false, 'isPortAvailable must detect occupied port');
    const fallbackPort = await mgr.allocateDynamicPort();
    assert(fallbackPort > 0 && fallbackPort !== fakePort, 'allocateDynamicPort must return a free port');
  } finally {
    await new Promise((resolve) => fakeServer.close(resolve));
  }

  // 5. Verify desktop log redaction masks sensitive strings
  const redacted = redactDesktopLog('Bearer abc.def.ghi token=secret123 https://u:pass9@h.local');
  assert(!redacted.includes('abc.def.ghi') && !redacted.includes('secret123') && !redacted.includes('pass9'));

  // 6. Verify Preload strict allowlist exposes zero Node primitives
  const preloadSrc = fs.readFileSync(path.resolve(__dirname, '../desktop/preload/index.js'), 'utf8');
  assert(!preloadSrc.includes('ipcRenderer.on') && !preloadSrc.includes("require('fs')"));
  assert(preloadSrc.includes('getAuthContext'));
  assert(preloadSrc.includes('getIntroPreferences') && preloadSrc.includes('replayDesktopSplash'));

  // 7. Verify Desktop Splash window CSP, singleton guard, preload isolation, HTML safety & intro preferences
  const splashCsp = buildSplashCspHeader();
  assert(splashCsp.includes("default-src 'none'"), 'Splash CSP must default to none');
  assert(!splashCsp.includes("'unsafe-inline'") && !splashCsp.includes("'unsafe-eval'"));

  const projectRoot = path.resolve(__dirname, '..');
  const splash1 = createSplashWindow(projectRoot);
  const splash2 = createSplashWindow(projectRoot);
  assert.strictEqual(splash1, splash2, 'Splash window must remain a singleton');
  assert.strictEqual(splash1.opts.webPreferences.nodeIntegration, false);
  assert.strictEqual(splash1.opts.webPreferences.contextIsolation, true);
  assert.strictEqual(splash1.opts.webPreferences.sandbox, true);
  splash1.close();

  const splashPreloadSrc = fs.readFileSync(
    path.resolve(__dirname, '../desktop/preload/splashPreload.js'),
    'utf8'
  );
  assert(!splashPreloadSrc.includes("require('fs')") && !splashPreloadSrc.includes('getAuthContext'));
  assert(splashPreloadSrc.includes('devstationSplash'));

  const splashHtml = fs.readFileSync(
    path.resolve(__dirname, '../desktop/splash/splash.html'),
    'utf8'
  );
  assert(!splashHtml.includes('https://') && !splashHtml.includes('http://'));

  const tmpPrefsDir = fs.mkdtempSync(path.join(os.tmpdir(), 'devstation-intro-prefs-'));
  try {
    const initial = loadIntroPreferences(tmpPrefsDir);
    assert.strictEqual(initial.showDesktopSplash, true);
    const saved = saveIntroPreferences(tmpPrefsDir, {
      showDesktopSplash: false,
      reduceIntroAnimations: true,
    });
    assert.strictEqual(saved.showDesktopSplash, false);
    assert.strictEqual(saved.reduceIntroAnimations, true);
    assert.strictEqual(loadIntroPreferences(tmpPrefsDir).showDesktopSplash, false);
  } finally {
    fs.rmSync(tmpPrefsDir, { recursive: true, force: true });
  }

  // 8. Verify IPC module resolution & allowlisted channel registration
  const { ipcMain } = require('electron');
  registerIpcHandlers(mgr);
  for (const ch of [
    'devstation:app:info',
    'devstation:agent:get-auth-context',
    'devstation:agent:status',
    'devstation:agent:restart',
    'devstation:intro:get-preferences',
    'devstation:intro:set-preferences',
    'devstation:intro:replay-splash',
    'devstation:splash:get-state',
    'devstation:splash:retry',
    'devstation:splash:continue',
    'devstation:splash:quit',
  ]) {
    assert.strictEqual(typeof ipcMain._handlers[ch], 'function', `Missing IPC handler: ${ch}`);
  }

  // 9. Verify desktop/main/index.js loads without missing relative module errors
  require('../desktop/main/index');

  console.log('Desktop security checks PASSED.');
}

runChecks().catch((err) => {
  console.error(err);
  process.exit(1);
});
