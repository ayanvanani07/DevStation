import {
  AlertTriangle,
  ArrowLeft,
  Play,
  RefreshCw,
  RotateCw,
  Square,
  Terminal,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  execInContainer,
  fetchContainerLogs,
  fetchContainerStats,
  inspectContainer,
  runContainerAction,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './ContainerDetail.css';

export function ContainerDetailPage() {
  const { containerId } = useParams();

  const [detail, setDetail] = useState(null);
  const [stats, setStats] = useState(null);
  const [logs, setLogs] = useState([]);
  const [tab, setTab] = useState('overview'); // overview | logs | exec
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [followLogs, setFollowLogs] = useState(false);

  const [shell, setShell] = useState('/bin/sh');
  const [command, setCommand] = useState('');
  const [execOutput, setExecOutput] = useState(null);
  const [executing, setExecuting] = useState(false);

  const reloadAll = async () => {
    setLoading(true);
    try {
      const [det, lg] = await Promise.all([
        inspectContainer(containerId),
        fetchContainerLogs(containerId, 200).catch(() => ({ lines: [] })),
      ]);
      setDetail(det);
      setLogs(lg.lines || []);
      if (det.running) {
        const st = await fetchContainerStats(containerId).catch(() => null);
        setStats(st);
      } else {
        setStats(null);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect container.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      inspectContainer(containerId),
      fetchContainerLogs(containerId, 200).catch(() => ({ lines: [] })),
    ])
      .then(async ([det, lg]) => {
        if (!active) return;
        setDetail(det);
        setLogs(lg.lines || []);
        if (det.running) {
          const st = await fetchContainerStats(containerId).catch(() => null);
          if (active) setStats(st);
        }
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to inspect container.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [containerId]);

  useEffect(() => {
    if (!followLogs || tab !== 'logs' || !detail?.running) return undefined;
    const id = setInterval(() => {
      fetchContainerLogs(containerId, 200)
        .then((res) => setLogs(res.lines || []))
        .catch(() => {});
    }, 3000);
    return () => clearInterval(id);
  }, [followLogs, tab, detail?.running, containerId]);

  const handleLifecycle = async (action) => {
    setError(null);
    try {
      await runContainerAction(containerId, action);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} container.`);
    }
  };

  const handleExec = async (e) => {
    e.preventDefault();
    if (!command.trim()) return;
    setExecuting(true);
    setError(null);
    try {
      const res = await execInContainer(containerId, {
        command: command.trim(),
        shell,
      });
      setExecOutput(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'In-container command execution failed.');
    } finally {
      setExecuting(false);
    }
  };

  return (
    <div className="ds-container-detail">
      <DockerNav
        rightSlot={
          <div className="ds-table__actions">
            <Link to="/docker/containers">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={13} />
                <span>Containers</span>
              </Button>
            </Link>
            <Button variant="secondary" size="sm" onClick={reloadAll} disabled={loading}>
              <RefreshCw size={13} />
              <span>Refresh</span>
            </Button>
            {detail && !detail.running && (
              <Button variant="secondary" size="sm" onClick={() => handleLifecycle('start')}>
                <Play size={12} />
                <span>Start</span>
              </Button>
            )}
            {detail?.running && (
              <>
                <Button variant="secondary" size="sm" onClick={() => handleLifecycle('stop')}>
                  <Square size={12} />
                  <span>Stop</span>
                </Button>
                <Button variant="secondary" size="sm" onClick={() => handleLifecycle('restart')}>
                  <RotateCw size={12} />
                  <span>Restart</span>
                </Button>
              </>
            )}
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {loading && !detail ? (
        <div className="ds-empty-state">Inspecting container details...</div>
      ) : detail && (
        <>
          <div className="ds-container-detail__header">
            <div>
              <h1 className="ds-page-title">{detail.name}</h1>
              <div className="ds-table__actions mono">
                <span>{detail.short_id}</span>
                <span>•</span>
                <span>{detail.image}</span>
                <Badge variant={detail.running ? 'success' : 'muted'}>{detail.state}</Badge>
              </div>
            </div>
          </div>

          <div className="ds-docker-stats">
            <div className="ds-docker-stat">
              <span className="ds-docker-stat__label">CPU Usage</span>
              <span className="ds-docker-stat__val mono">{stats?.cpu_percent || '—'}</span>
            </div>
            <div className="ds-docker-stat">
              <span className="ds-docker-stat__label">Memory Usage</span>
              <span className="ds-docker-stat__val mono">{stats?.mem_usage || '—'}</span>
            </div>
            <div className="ds-docker-stat">
              <span className="ds-docker-stat__label">Network I/O</span>
              <span className="ds-docker-stat__val mono">{stats?.net_io || '—'}</span>
            </div>
            <div className="ds-docker-stat">
              <span className="ds-docker-stat__label">Block I/O</span>
              <span className="ds-docker-stat__val mono">{stats?.block_io || '—'}</span>
            </div>
          </div>

          <nav className="ds-tabs" aria-label="Container detail sections">
            <button
              type="button"
              className={`ds-tab ${tab === 'overview' ? 'is-active' : ''}`}
              onClick={() => setTab('overview')}
            >
              Overview, Mounts &amp; Env
            </button>
            <button
              type="button"
              className={`ds-tab ${tab === 'logs' ? 'is-active' : ''}`}
              onClick={() => setTab('logs')}
            >
              Logs ({logs.length})
            </button>
            <button
              type="button"
              className={`ds-tab ${tab === 'exec' ? 'is-active' : ''}`}
              onClick={() => setTab('exec')}
            >
              Container Terminal (Exec)
            </button>
          </nav>

          {tab === 'overview' && (
            <div className="ds-container-detail__grid">
              <Card title="Runtime & Network" subtitle="Container metadata, ports, and attached networks.">
                <dl className="ds-kv-list">
                  <div className="ds-kv-list__row">
                    <dt>Restart Policy / Count</dt>
                    <dd className="mono">
                      {detail.restart_policy || 'none'} ({detail.restart_count} restarts)
                    </dd>
                  </div>
                  <div className="ds-kv-list__row">
                    <dt>Ports</dt>
                    <dd className="mono">{detail.ports.join(', ') || '—'}</dd>
                  </div>
                  <div className="ds-kv-list__row">
                    <dt>Networks</dt>
                    <dd className="mono">
                      {Object.keys(detail.networks || {}).join(', ') || '—'}
                    </dd>
                  </div>
                  <div className="ds-kv-list__row">
                    <dt>Started At</dt>
                    <dd className="mono">{detail.started_at || '—'}</dd>
                  </div>
                </dl>
              </Card>

              <Card title="Environment Variables" subtitle="Sensitive credential keys are automatically masked.">
                {detail.env.length === 0 ? (
                  <div className="ds-empty-state">No environment variables configured.</div>
                ) : (
                  <div className="ds-table-wrap">
                    <table className="ds-table">
                      <thead>
                        <tr>
                          <th>Key</th>
                          <th>Value</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.env.map((e, idx) => (
                          <tr key={`${e.key}-${idx}`}>
                            <td className="mono">{e.key}</td>
                            <td className="mono">{e.value}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === 'logs' && (
            <Card
              title="Container Logs"
              subtitle="Bounded to latest 200 lines."
              action={
                <div className="ds-table__actions">
                  {detail.running && (
                    <label className="ds-checkbox">
                      <input
                        type="checkbox"
                        checked={followLogs}
                        onChange={(e) => setFollowLogs(e.target.checked)}
                      />
                      <span>Follow (3s)</span>
                    </label>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={async () => {
                      const res = await fetchContainerLogs(containerId, 200);
                      setLogs(res.lines || []);
                    }}
                  >
                    Refresh Logs
                  </Button>
                </div>
              }
            >
              {logs.length === 0 ? (
                <div className="ds-empty-state">No logs emitted by container.</div>
              ) : (
                <pre className="ds-docker-logs mono">{logs.join('\n')}</pre>
              )}
            </Card>
          )}

          {tab === 'exec' && (
            <Card
              title="Execute Command Inside Container"
              subtitle="Runs via docker exec strictly inside the selected running container namespace — never a host shell."
            >
              <form className="ds-form" onSubmit={handleExec}>
                <div className="ds-container-exec-row">
                  <select
                    className="ds-input mono"
                    value={shell}
                    onChange={(e) => setShell(e.target.value)}
                    aria-label="Container shell"
                  >
                    <option value="/bin/sh">/bin/sh</option>
                    <option value="/bin/bash">/bin/bash</option>
                    <option value="ash">ash</option>
                    <option value="pwsh">pwsh</option>
                  </select>
                  <input
                    type="text"
                    className="ds-input mono"
                    value={command}
                    onChange={(e) => setCommand(e.target.value)}
                    placeholder="ls -la /app"
                    aria-label="Container command"
                    disabled={!detail.running}
                    required
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    disabled={!detail.running || executing || !command.trim()}
                  >
                    <Terminal size={13} />
                    <span>{executing ? 'Running...' : 'Execute'}</span>
                  </Button>
                </div>
                {!detail.running && (
                  <div className="ds-db-conn-err">
                    Container must be running to execute commands inside it.
                  </div>
                )}
              </form>

              {execOutput && (
                <div className="ds-container-exec-out">
                  <div className="mono ds-hosted-proj-sub">
                    Exit code: {execOutput.exit_code} • Shell: {execOutput.shell} (inside container)
                  </div>
                  <pre className="ds-docker-logs mono">
                    {[execOutput.stdout, execOutput.stderr].filter(Boolean).join('\n') || '(no output)'}
                  </pre>
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
