const { spawn } = require('child_process');
const electronBinary = require('electron');

const env = { ...process.env };
// Integrated terminals inside Electron-based IDEs may set ELECTRON_RUN_AS_NODE=1,
// which forces electron.exe to behave as plain Node.js and breaks `require('electron')`.
delete env.ELECTRON_RUN_AS_NODE;

const args = process.argv.slice(2);
const targetArgs = args.length > 0 ? args : ['.'];

const child = spawn(electronBinary, targetArgs, {
  stdio: 'inherit',
  env,
  windowsHide: false,
});

child.on('exit', (code, signal) => {
  if (code === null) {
    console.error(`Electron exited with signal ${signal}`);
    process.exit(1);
  }
  process.exit(code);
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    if (!child.killed) {
      child.kill(signal);
    }
  });
}
