/**
 * Desktop shell security, IPC allowlist, CSP builder, and AgentManager verification script.
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');

// Mock Electron core APIs minimally to unit-test security guards in desktop/main
const Module = require('module');
const origLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === 'electron') {
    return {
      app: { isPackaged: true, getName: () => 'DevStation', getVersion: () => '0.2.0' },
      BrowserWindow: class {},
      session: { defaultSession: { webRequest: { onHeadersReceived: () => {} } } },
    };
  }
  return origLoad.apply(this, arguments);
};

const { buildCspHeader, isAllowedNavigation } = require('../desktop/main/window');
const { AgentManager } = require('../desktop/main/agentManager');

// 1. Verify CSP rules deny unsafe objects/frames and inline scripts in packaged builds
const prodCsp = buildCspHeader(true);
assert(prodCsp.includes("object-src 'none'"), 'Packaged CSP must block plugins/objects');
assert(prodCsp.includes("frame-ancestors 'none'"), 'Packaged CSP must block framing');
assert(!prodCsp.includes("'unsafe-eval'"), 'Packaged CSP must not allow unsafe-eval');

// 2. Verify navigation guard rejects arbitrary HTTP(S) external origins in packaged mode
assert.strictEqual(isAllowedNavigation('file:///C:/Program%20Files/DevStation/index.html'), true);
assert.strictEqual(isAllowedNavigation('http://127.0.0.1:5173/'), false);
assert.strictEqual(isAllowedNavigation('https://untrusted.example/'), false);

// 3. Verify AgentManager generates cryptographically strong per-launch desktop token
const mgr = new AgentManager(path.resolve(__dirname, '..'));
assert(mgr.getDesktopToken().length === 64, 'Desktop token must be 32-byte hex');

// 4. Verify Preload strict allowlist exposes zero Node primitives
const preloadSrc = fs.readFileSync(path.resolve(__dirname, '../desktop/preload/index.js'), 'utf8');
assert(!preloadSrc.includes('ipcRenderer.on') && !preloadSrc.includes('require(\'fs\')'));
assert(preloadSrc.includes('getAuthContext'));

console.log('Desktop security checks PASSED.');
