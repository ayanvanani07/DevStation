const { app } = require('electron');
const { spawn, execFileSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const net = require('net');
const os = require('os');
const path = require('path');

const AGENT_HOST = process.env.DEVSTATION_HOST || '127.0.0.1';
const AGENT_PORT = Number(process.env.DEVSTATION_PORT || 8765);
const AGENT_URL = `http://${AGENT_HOST}:${AGENT_PORT}`;
const MAX_DESKTOP_LOG_BYTES = 2 * 1024 * 1024;
const MAX_DESKTOP_LOG_BACKUPS = 3;

function redactDesktopLog(raw) {
  return String(raw || '')
    .replace(/(Bearer\s+)[^\s,;]+/gi, '$1[REDACTED]')
    .replace(/([a-zA-Z][a-zA-Z0-9+.-]*:\/\/[^:/@\s]+:)([^@\s]+)(@)/g, '$1[REDACTED]$3')
    .replace(/(token|password|passwd|secret|api[_-]?key|desktop_token)\s*[:=]\s*([^\s,;]+)/gi, '$1=[REDACTED]');
}

function rotateDesktopLogIfNeeded(logPath) {
  try {
    if (!fs.existsSync(logPath)) return;
    if (fs.statSync(logPath).size < MAX_DESKTOP_LOG_BYTES) return;
    for (let i = MAX_DESKTOP_LOG_BACKUPS - 1; i >= 1; i -= 1) {
      const src = `${logPath}.${i}`;
      const dst = `${logPath}.${i + 1}`;
      if (fs.existsSync(dst)) fs.unlinkSync(dst);
      if (fs.existsSync(src)) fs.renameSync(src, dst);
    }
    const first = `${logPath}.1`;
    if (fs.existsSync(first)) fs.unlinkSync(first);
    fs.renameSync(logPath, first);
  } catch {
    // Non-fatal if log rotation cannot rename open file
  }
}

function writeDesktopLog(level, message) {
  try {
    const logDir = path.join(os.homedir(), '.devstation', 'logs');
    fs.mkdirSync(logDir, { recursive: true });
    const logPath = path.join(logDir, 'desktop.log');
    rotateDesktopLogIfNeeded(logPath);
    const cleanMsg = redactDesktopLog(message);
    const line = `${new Date().toISOString()} | ${level.padEnd(5)} | [desktop] ${cleanMsg}\n`;
    fs.appendFileSync(logPath, line, 'utf8');
  } catch {
    // Non-fatal if user profile log write fails
  }
}

class AgentManager {
  constructor(projectRoot) {
    this.projectRoot = projectRoot;
    this.agentDir = path.join(projectRoot, 'agent');
    this.host = AGENT_HOST;
    this.port = AGENT_PORT;
    this.process = null;
    this.managedByDesktop = false;
    this.lastError = null;
    this.stopping = false;
    // Per-launch ephemeral token shared ONLY between Electron main process, child agent env, and allowlisted IPC.
    this.desktopToken = crypto.randomBytes(32).toString('hex');
  }

  getUrl() {
    return `http://${this.host}:${this.port}`;
  }

  getDesktopToken() {
    return this.desktopToken;
  }

  resolveLaunchTarget(port = this.port) {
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
          args: ['-m', 'uvicorn', 'main:app', '--host', this.host, '--port', String(port)],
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

  probeHealth(timeoutMs = 1500, port = this.port) {
    return new Promise((resolve) => {
      const url = `http://${this.host}:${port}/api/v1/health`;
      const req = http.get(url, { timeout: timeoutMs }, (res) => {
        let body = '';
        res.on('data', (chunk) => {
          if (body.length < 4096) body += chunk;
        });
        res.on('end', () => {
          if (res.statusCode !== 200) {
            resolve(false);
            return;
          }
          try {
            const parsed = JSON.parse(body);
            resolve(Boolean(parsed && parsed.service === 'DevStation Agent'));
          } catch {
            resolve(false);
          }
        });
      });
      req.on('error', () => resolve(false));
      req.on('timeout', () => {
        req.destroy();
        resolve(false);
      });
    });
  }

  isPortAvailable(port) {
    return new Promise((resolve) => {
      const server = net.createServer();
      server.unref();
      server.once('error', () => resolve(false));
      server.once('listening', () => {
        server.close(() => resolve(true));
      });
      server.listen(port, this.host);
    });
  }

  allocateDynamicPort() {
    return new Promise((resolve, reject) => {
      const server = net.createServer();
      server.unref();
      server.once('error', reject);
      server.once('listening', () => {
        const addr = server.address();
        const chosen = typeof addr === 'object' && addr ? addr.port : 0;
        server.close((err) => {
          if (err) reject(err);
          else resolve(chosen);
        });
      });
      server.listen(0, this.host);
    });
  }

  async waitForReady(maxWaitMs = 16000, intervalMs = 300) {
    const deadline = Date.now() + maxWaitMs;
    while (Date.now() < deadline) {
      if (await this.probeHealth(1000, this.port)) {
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

    // Never spawn a duplicate agent if a genuine DevStation Agent is already listening on loopback.
    const alreadyRunning = await this.probeHealth(1000, this.port);
    if (alreadyRunning) {
      writeDesktopLog('INFO', `Attached to existing agent listening at ${this.getUrl()}.`);
      return {
        started: true,
        managedByDesktop: this.managedByDesktop,
        external: !this.managedByDesktop,
        url: this.getUrl(),
      };
    }

    if (this.process && this.process.exitCode === null) {
      const ready = await this.waitForReady();
      return { started: ready, managedByDesktop: true, external: false, url: this.getUrl() };
    }

    // If default port is occupied by another unrelated local service, dynamically select an available loopback port.
    const preferredFree = await this.isPortAvailable(this.port);
    if (!preferredFree) {
      const prevPort = this.port;
      this.port = await this.allocateDynamicPort();
      writeDesktopLog(
        'WARN',
        `Loopback port ${prevPort} is occupied by another process; assigned dynamic loopback port ${this.port}.`
      );
    }

    const target = this.resolveLaunchTarget(this.port);
    if (!target) {
      this.lastError =
        'DevStation Agent executable was not found. Reinstall DevStation or run `npm run build:agent`.';
      writeDesktopLog('ERROR', this.lastError);
      return { started: false, managedByDesktop: false, error: this.lastError, url: this.getUrl() };
    }

    this.stopping = false;
    const isPackaged = app.isPackaged;
    const childEnv = {
      ...process.env,
      PYTHONUNBUFFERED: '1',
      DEVSTATION_HOST: this.host,
      DEVSTATION_PORT: String(this.port),
      DEVSTATION_DESKTOP_TOKEN: this.desktopToken,
      DEVSTATION_REQUIRE_AUTH: isPackaged
        ? 'true'
        : process.env.DEVSTATION_REQUIRE_AUTH || 'false',
      DEVSTATION_ENV: isPackaged ? 'production' : process.env.DEVSTATION_ENV || 'development',
    };

    writeDesktopLog('INFO', `Starting agent (${target.mode}) on ${this.getUrl()}: ${target.command}`);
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
      url: this.getUrl(),
    };
  }

  async getStatus() {
    const healthy = await this.probeHealth(1000, this.port);
    return {
      running: healthy,
      managedByDesktop: this.managedByDesktop && Boolean(this.process),
      pid: this.process ? this.process.pid : null,
      url: this.getUrl(),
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

    const healthy = await this.probeHealth(1000, this.port);
    if (healthy) {
      return {
        started: true,
        managedByDesktop: false,
        external: true,
        message: 'Agent is running externally and was not started by Electron.',
        url: this.getUrl(),
      };
    }

    return this.ensureStarted();
  }
}

module.exports = { AgentManager, AGENT_URL, redactDesktopLog };
