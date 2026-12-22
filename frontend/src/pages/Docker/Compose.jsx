import { AlertTriangle, FileText, Play, RefreshCw, RotateCw, Square, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchComposeLogs,
  fetchComposeProjects,
  inspectComposeProject,
  runComposeOperation,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './Compose.css';

export function ComposePage() {
  const { projectId } = useParams();

  const [projects, setProjects] = useState([]);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [inspecting, setInspecting] = useState(false);
  const [busyOp, setBusyOp] = useState(false);
  const [error, setError] = useState(null);
  const [confirmOp, setConfirmOp] = useState(null); // { operation, project }

  const loadProjects = async () => {
    setLoading(true);
    try {
      const list = await fetchComposeProjects();
      setProjects(list);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to discover Compose projects.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchComposeProjects()
      .then((list) => {
        if (!active) return;
        setProjects(list);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to discover Compose projects.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!projectId) return undefined;
    let active = true;
    inspectComposeProject(Number(projectId))
      .then((det) => {
        if (active) {
          setSelectedDetail(det);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to inspect Compose project.');
        }
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleInspect = async (pid) => {
    setInspecting(true);
    setError(null);
    try {
      const det = await inspectComposeProject(pid);
      setSelectedDetail(det);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect Compose config.');
    } finally {
      setInspecting(false);
    }
  };

  const handleExecuteOp = async (operation, confirmAction = false) => {
    if (!selectedDetail) return;
    setBusyOp(true);
    setError(null);
    try {
      await runComposeOperation(operation, {
        project_id: selectedDetail.project_id,
        confirm_action: confirmAction,
      });
      setConfirmOp(null);
      await handleInspect(selectedDetail.project_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Compose ${operation} failed.`);
    } finally {
      setBusyOp(false);
    }
  };

  const handleLoadLogs = async (service = null) => {
    if (!selectedDetail) return;
    setError(null);
    try {
      const res = await fetchComposeLogs(selectedDetail.project_id, service, 200);
      setLogs(res.lines || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load Compose logs.');
    }
  };

  return (
    <div className="ds-docker-compose">
      <DockerNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={loadProjects} disabled={loading}>
            <RefreshCw size={13} />
            <span>Scan Registered Projects</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-docker-compose__layout">
        <Card
          title="Discovered Compose Projects"
          subtitle="Scans registered DevStation project roots read-only without executing files."
        >
          {loading ? (
            <div className="ds-empty-state">Scanning registered project roots...</div>
          ) : projects.length === 0 ? (
            <div className="ds-empty-state">
              No compose.yaml / docker-compose.yml files found inside registered DevStation projects.
            </div>
          ) : (
            <div className="ds-docker-compose__list">
              {projects.map((p) => {
                const isSelected = selectedDetail?.project_id === p.project_id;
                return (
                  <div
                    key={p.project_id}
                    className={`ds-api-col-card ${isSelected ? 'is-selected' : ''}`}
                  >
                    <Link
                      to={`/docker/compose/${p.project_id}`}
                      onClick={() => handleInspect(p.project_id)}
                      className="ds-api-col-card__main"
                    >
                      <div className="ds-api-col-card__title">{p.project_name}</div>
                      <div className="ds-api-col-card__desc mono">{p.compose_file}</div>
                    </Link>
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={inspecting}
                      onClick={() => handleInspect(p.project_id)}
                    >
                      Inspect
                    </Button>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <Card
          title={selectedDetail ? `Compose: ${selectedDetail.compose_name}` : 'Compose Workspace'}
          subtitle={
            selectedDetail
              ? `${selectedDetail.project_path} • ${selectedDetail.compose_file}`
              : 'Select a Compose project to inspect services, status, and run actions.'
          }
          action={
            selectedDetail && (
              <div className="ds-table__actions">
                <Button
                  variant="primary"
                  size="sm"
                  disabled={busyOp}
                  onClick={() => setConfirmOp({ operation: 'up', project: selectedDetail })}
                >
                  <Play size={12} />
                  <span>Up</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busyOp}
                  onClick={() => handleExecuteOp('start', true)}
                >
                  <span>Start</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busyOp}
                  onClick={() => handleExecuteOp('stop', true)}
                >
                  <Square size={12} />
                  <span>Stop</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busyOp}
                  onClick={() => handleExecuteOp('restart', true)}
                >
                  <RotateCw size={12} />
                  <span>Restart</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busyOp}
                  onClick={() => setConfirmOp({ operation: 'down', project: selectedDetail })}
                >
                  <Trash2 size={12} />
                  <span>Down</span>
                </Button>
                <Button variant="secondary" size="sm" onClick={() => handleLoadLogs()}>
                  <FileText size={12} />
                  <span>Logs</span>
                </Button>
              </div>
            )
          }
        >
          {!selectedDetail ? (
            <div className="ds-empty-state">Select a discovered Compose project on the left.</div>
          ) : (
            <div className="ds-form">
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Service</th>
                      <th>Image</th>
                      <th>State</th>
                      <th>Ports</th>
                      <th>Logs</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedDetail.services.map((svc) => (
                      <tr key={svc.name}>
                        <td className="mono">{svc.name}</td>
                        <td className="mono">{svc.image || '—'}</td>
                        <td>
                          <Badge variant={svc.state === 'running' ? 'success' : 'muted'}>
                            {svc.state}
                          </Badge>
                        </td>
                        <td className="mono">{svc.ports.join(', ') || '—'}</td>
                        <td>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleLoadLogs(svc.name)}
                          >
                            Logs
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {logs.length > 0 && (
                <pre className="ds-docker-logs mono">{logs.join('\n')}</pre>
              )}
            </div>
          )}
        </Card>
      </div>

      <ConfirmDialog
        open={Boolean(confirmOp)}
        title={`Confirm docker compose ${confirmOp?.operation || ''}`}
        message={
          confirmOp
            ? `Run 'docker compose ${confirmOp.operation}' for project "${confirmOp.project.project_name}"?`
            : ''
        }
        detail={
          confirmOp
            ? `Working directory: ${confirmOp.project.project_path} (${confirmOp.project.compose_file})`
            : ''
        }
        confirmLabel={`Run ${confirmOp?.operation || ''}`}
        busy={busyOp}
        onConfirm={() => confirmOp && handleExecuteOp(confirmOp.operation, true)}
        onCancel={() => setConfirmOp(null)}
      />
    </div>
  );
}
