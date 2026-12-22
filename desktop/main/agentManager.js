const { app } = require('electron');
const { spawn, execFileSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');

const AGENT_HOST = process.env.DEVSTATION_HOST || '127.0.0.1';
const AGENT_PORT = Number(process.env.DEVSTATION_PORT || 8765);
const AGENT_URL = `http://${AGENT_HOST}:${AGENT_PORT}`;

function writeDesktopLog(level, message) {
  try {
    const logDir = path.join(os.homedir(), '.devstation', 'logs');
    fs.mkdirSync(logDir, { recursive: true });
    const line = `${new Date().toISOString()} | ${level.padEnd(5)} | [desktop] ${message}\n`;
    fs.appendFileSync(path.join(logDir, 'desktop.log'), line, 'utf8');
  } catch {
    // Non-fatal if user profile log write fails
  }
}

class AgentManager {
  constructor(projectRoot) {
    this.projectRoot = projectRoot;
    this.agentDir = path.join(projectRoot, 'agent');
    this.process = null;
    this.managedByDesktop = false;
    this.lastError = null;
    this.stopping = false;
    // Per-launch ephemeral token shared ONLY between Electron main process, child agent env, and allowlisted IPC.
    this.desktopToken = crypto.randomBytes(32).toString('hex');
  }

  getUrl() {
    return AGENT_URL;
  }

  getDesktopToken() {
    return this.desktopToken;
  }

  resolveLaunchTarget() {
    const exeName = process.platform === 'win32' ? 'devstation-agent.exe' : 'devstation-agent';

    // 1. Packaged Electron resource executable (standalone Windows installer / unpacked dist)
    if (app.isPackaged && process.resourcesPath) {
      const packagedExe = path.join(process.resourcesPath, 'agent-bin', exeName);
      if (fs.existsSync(packagedExe)) {
        return {
          mode: 'bundled-binary',
          command: packagedExe,
          args: [],
          cwd: path.dirname(packagedExe),
        };
      }
    }

    // 2. Local standalone binary built via npm run build:agent (useful during release validation)
    const localBuiltExe = path.join(this.agentDir, 'dist', 'devstation-agent', exeName);
    if (process.env.DEVSTATION_USE_BUNDLED_AGENT === 'true' && fs.existsSync(localBuiltExe)) {
      return {
        mode: 'bundled-binary',
        command: localBuiltExe,
        args: [],
        cwd: path.dirname(localBuiltExe),
      };
    }

    // 3. Development virtualenv fallback (only in unpackaged development runs)
    if (!app.isPackaged) {
      const devPython =
        process.platform === 'win32'
          ? path.join(this.agentDir, 'venv', 'Scripts', 'python.exe')
          : path.join(this.agentDir, 'venv', 'bin', 'python');
      if (fs.existsSync(devPython)) {
        return {
          mode: 'dev-venv',
          command: devPython,
          args: ['-m', 'uvicorn', 'main:app', '--host', AGENT_HOST, '--port', String(AGENT_PORT)],
          cwd: this.agentDir,
        };
      }
    }

    // Fallback to packaged binary if built locally even when unpacked
    if (fs.existsSync(localBuiltExe)) {
      return {
        mode: 'bundled-binary',
        command: localBuiltExe,
        args: [],
        cwd: path.dirname(localBuiltExe),
      };
    }

    return null;
  }

  probeHealth(timeoutMs = 1500) {
    return new Promise((resolve) => {
      const req = http.get(`${AGENT_URL}/api/v1/health`, { timeout: timeoutMs }, (res) => {
        res.resume();
        resolve(res.statusCode >= 200 && res.statusCode < 500);
      });
      req.on('error', () => resolve(false));
      req.on('timeout', () => {
        req.destroy();
        resolve(false);
      });
    });
  }

  async waitForReady(maxWaitMs = 16000, intervalMs = 300) {
    const deadline = Date.now() + maxWaitMs;
    while (Date.now() < deadline) {
      if (await this.probeHealth(1000)) {
        return true;
      }
      if (this.process && this.process.exitCode !== null) {
        return false;
      }
      await new Promise((r) => setTimeout(r, intervalMs));
    }
    return false;
  }

  async ensureStarted() {
    this.lastError = null;

    // Never spawn a duplicate agent if one is already listening on loopback.
    const alreadyRunning = await this.probeHealth(1000);
    if (alreadyRunning) {
      writeDesktopLog('INFO', `Attached to existing agent listening at ${AGENT_URL}.`);
      return {
        started: true,
        managedByDesktop: this.managedByDesktop,
        external: !this.managedByDesktop,
        url: AGENT_URL,
      };
    }

    if (this.process && this.process.exitCode === null) {
      const ready = await this.waitForReady();
      return { started: ready, managedByDesktop: true, external: false, url: AGENT_URL };
    }

    const target = this.resolveLaunchTarget();
    if (!target) {
      this.lastError =
        'DevStation Agent executable was not found. Reinstall DevStation or run `npm run build:agent`.';
      writeDesktopLog('ERROR', this.lastError);
      return { started: false, managedByDesktop: false, error: this.lastError, url: AGENT_URL };
    }

    this.stopping = false;
    const isPackaged = app.isPackaged;
    const childEnv = {
      ...process.env,
      PYTHONUNBUFFERED: '1',
      DEVSTATION_HOST: AGENT_HOST,
      DEVSTATION_PORT: String(AGENT_PORT),
      DEVSTATION_DESKTOP_TOKEN: this.desktopToken,
      DEVSTATION_REQUIRE_AUTH: isPackaged
        ? 'true'
        : process.env.DEVSTATION_REQUIRE_AUTH || 'false',
      DEVSTATION_ENV: isPackaged ? 'production' : process.env.DEVSTATION_ENV || 'development',
    };

    writeDesktopLog('INFO', `Starting agent (${target.mode}): ${target.command}`);
    const child = spawn(target.command, target.args, {
      cwd: target.cwd,
      env: childEnv,
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    });

    this.process = child;
    this.managedByDesktop = true;

    child.stdout.on('data', (chunk) => {
      const line = chunk.toString().trim();
      if (line) {
        console.log(`[agent] ${line}`);
      }
    });

    child.stderr.on('data', (chunk) => {
      const line = chunk.toString().trim();
      if (line) {
        console.error(`[agent] ${line}`);
        if (line.toLowerCase().includes('error') || line.toLowerCase().includes('traceback')) {
          writeDesktopLog('ERROR', line.slice(0, 400));
        }
      }
    });

    child.on('exit', (code, signal) => {
      if (!this.stopping && code !== 0) {
        this.lastError = `Agent exited unexpectedly (code=${code}, signal=${signal || 'none'})`;
        writeDesktopLog('ERROR', this.lastError);
      }
      this.process = null;
      this.managedByDesktop = false;
    });

    const ready = await this.waitForReady();
    if (!ready && !this.lastError) {
      this.lastError = 'Timed out waiting for local DevStation Agent health check.';
      writeDesktopLog('ERROR', this.lastError);
    }

    return {
      started: ready,
      managedByDesktop: this.managedByDesktop,
      external: false,
      error: this.lastError,
      url: AGENT_URL,
    };
  }

  async getStatus() {
    const healthy = await this.probeHealth(1000);
    return {
      running: healthy,
      managedByDesktop: this.managedByDesktop && Boolean(this.process),
      pid: this.process ? this.process.pid : null,
      url: AGENT_URL,
      lastError: this.lastError,
    };
  }

  async stop() {
    if (!this.process || !this.managedByDesktop) {
      return;
    }

    this.stopping = true;
    const pid = this.process.pid;
    writeDesktopLog('INFO', `Stopping managed agent process PID ${pid}.`);

    try {
      if (process.platform === 'win32' && pid) {
        execFileSync('taskkill', ['/pid', String(pid), '/T', '/F'], {
          stdio: 'ignore',
          windowsHide: true,
        });
      } else {
        this.process.kill('SIGTERM');
      }
    } catch {
      // Process may have already exited.
    } finally {
      this.process = null;
      this.managedByDesktop = false;
    }
  }

  async restart() {
    if (this.managedByDesktop && this.process) {
      await this.stop();
      return this.ensureStarted();
    }

    const healthy = await this.probeHealth(1000);
    if (healthy) {
      return {
        started: true,
        managedByDesktop: false,
        external: true,
        message: 'Agent is running externally and was not started by Electron.',
        url: AGENT_URL,
      };
    }

    return this.ensureStarted();
  }
}

module.exports = { AgentManager, AGENT_URL };
