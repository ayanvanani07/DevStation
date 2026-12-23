const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const rootDir = path.resolve(__dirname, '..');
const venvPython =
  process.platform === 'win32'
    ? path.join(rootDir, 'agent', 'venv', 'Scripts', 'python.exe')
    : path.join(rootDir, 'agent', 'venv', 'bin', 'python');

const candidates = [];
if (fs.existsSync(venvPython)) {
  candidates.push(venvPython);
}
candidates.push('python');
if (process.platform !== 'win32') {
  candidates.push('python3');
}

const args = process.argv.slice(2);
for (const exe of candidates) {
  const res = spawnSync(exe, args, {
    cwd: rootDir,
    stdio: 'inherit',
    shell: false,
  });
  if (res.error && res.error.code === 'ENOENT') {
    continue;
  }
  if (res.error) {
    console.error(`Failed to launch Python (${exe}):`, res.error.message);
    process.exit(1);
  }
  process.exit(res.status === null ? 1 : res.status);
}

console.error('No Python interpreter found in agent/venv or system PATH.');
process.exit(1);
