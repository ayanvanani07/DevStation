const { spawn, execFileSync } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');

const AGENT_HOST = process.env.DEVSTATION_HOST || '127.0.0.1';
const AGENT_PORT = Number(process.env.DEVSTATION_PORT || 8765);
const AGENT_URL = `http://${AGENT_HOST}:${AGENT_PORT}`;

class AgentManager {
  constructor(projectRoot) {
    this.projectRoot = projectRoot;
    this.agentDir = path.join(projectRoot, 'agent');
    this.process = null;
    this.managedByDesktop = false;
    this.lastError = null;
    this.stopping = false;
  }

  getUrl() {
    return AGENT_URL;
  }

  resolvePythonExecutable() {
    const candidates =
      process.platform === 'win32'
        ? [path.join(this.agentDir, 'venv', 'Scripts', 'python.exe')]
        : [path.join(this.agentDir, 'venv', 'bin', 'python')];

    for (const candidate of candidates) {
      if (fs.existsSync(candidate)) {
        return candidate;
      }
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

  async waitForReady(maxWaitMs = 12000, intervalMs = 300) {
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

    const pythonPath = this.resolvePythonExecutable();
    if (!pythonPath) {
      this.lastError = 'Python virtual environment not found in agent/venv.';
      return { started: false, managedByDesktop: false, error: this.lastError, url: AGENT_URL };
    }

    this.stopping = false;
    const child = spawn(
      pythonPath,
      ['-m', 'uvicorn', 'main:app', '--host', AGENT_HOST, '--port', String(AGENT_PORT)],
      {
        cwd: this.agentDir,
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        windowsHide: true,
      }
    );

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
      }
    });

    child.on('exit', (code, signal) => {
      if (!this.stopping && code !== 0) {
        this.lastError = `Agent exited unexpectedly (code=${code}, signal=${signal || 'none'})`;
      }
      this.process = null;
      this.managedByDesktop = false;
    });

    const ready = await this.waitForReady();
    if (!ready && !this.lastError) {
      this.lastError = 'Timed out waiting for local FastAPI agent health check.';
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
