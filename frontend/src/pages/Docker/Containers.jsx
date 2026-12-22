import {
  AlertTriangle,
  Pause,
  Play,
  RefreshCw,
  RotateCw,
  Search,
  Square,
  Trash2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchContainers,
  removeContainer,
  runContainerAction,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './Containers.css';

function containerStateVariant(state) {
  if (state === 'running') return 'success';
  if (state === 'paused') return 'warning';
  if (state === 'exited' || state === 'dead') return 'error';
  return 'muted';
}

export function ContainersPage() {
  const [containers, setContainers] = useState([]);
  const [showAll, setShowAll] = useState(true);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [removing, setRemoving] = useState(false);

  const reload = async (allFlag = showAll) => {
    setLoading(true);
    try {
      const items = await fetchContainers(allFlag);
      setContainers(items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load containers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchContainers(showAll)
      .then((items) => {
        if (!active) return;
        setContainers(items);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load containers.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [showAll]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return containers;
    return containers.filter((c) =>
      `${c.name} ${c.short_id} ${c.image} ${c.status}`.toLowerCase().includes(q)
    );
  }, [containers, search]);

  const handleLifecycle = async (cid, action) => {
    setBusyId(cid);
    setError(null);
    try {
      await runContainerAction(cid, action);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Container ${action} failed.`);
    } finally {
      setBusyId(null);
    }
  };

  const handleConfirmRemove = async () => {
    if (!removeTarget) return;
    setRemoving(true);
    setError(null);
    try {
      await removeContainer(removeTarget.id, {
        force: removeTarget.state === 'running',
        confirmRemove: true,
      });
      setRemoveTarget(null);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove container.');
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="ds-docker-containers">
      <DockerNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={() => reload()} disabled={loading}>
            <RefreshCw size={13} />
            <span>Refresh</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Docker Containers"
        subtitle={`${filtered.length} container${filtered.length === 1 ? '' : 's'}`}
        action={
          <div className="ds-docker-containers__filters">
            <label className="ds-checkbox">
              <input
                type="checkbox"
                checked={showAll}
                onChange={(e) => setShowAll(e.target.checked)}
              />
              <span>Show stopped</span>
            </label>
            <div className="ds-projects__search-wrap">
              <Search size={13} className="ds-projects__search-icon" />
              <input
                type="search"
                className="ds-input ds-projects__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, image, ID..."
                aria-label="Search Docker containers"
              />
            </div>
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading Docker containers...</div>
        ) : filtered.length === 0 ? (
          <div className="ds-empty-state">No Docker containers found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Container</th>
                  <th>Image</th>
                  <th>State</th>
                  <th>Ports</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c) => {
                  const isRunning = c.state === 'running';
                  const isPaused = c.state === 'paused';
                  return (
                    <tr key={c.id}>
                      <td>
                        <Link to={`/docker/containers/${c.id}`} className="ds-table__link">
                          {c.name}
                        </Link>
                        <div className="mono ds-hosted-proj-sub">
                          {c.short_id} • {c.status}
                        </div>
                      </td>
                      <td className="mono">{c.image}</td>
                      <td>
                        <Badge variant={containerStateVariant(c.state)}>{c.state}</Badge>
                      </td>
                      <td className="mono ds-docker-ports">
                        {c.ports.length ? c.ports.join(', ') : '—'}
                      </td>
                      <td>
                        <div className="ds-table__actions">
                          {!isRunning && !isPaused && (
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyId === c.id}
                              onClick={() => handleLifecycle(c.id, 'start')}
                              aria-label={`Start ${c.name}`}
                            >
                              <Play size={12} />
                            </Button>
                          )}
                          {(isRunning || isPaused) && (
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyId === c.id}
                              onClick={() => handleLifecycle(c.id, 'stop')}
                              aria-label={`Stop ${c.name}`}
                            >
                              <Square size={12} />
                            </Button>
                          )}
                          {isRunning && (
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyId === c.id}
                              onClick={() => handleLifecycle(c.id, 'pause')}
                              aria-label={`Pause ${c.name}`}
                            >
                              <Pause size={12} />
                            </Button>
                          )}
                          {isPaused && (
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={busyId === c.id}
                              onClick={() => handleLifecycle(c.id, 'unpause')}
                              aria-label={`Unpause ${c.name}`}
                            >
                              <Play size={12} />
                            </Button>
                          )}
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={busyId === c.id}
                            onClick={() => handleLifecycle(c.id, 'restart')}
                            aria-label={`Restart ${c.name}`}
                          >
                            <RotateCw size={12} />
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={busyId === c.id}
                            onClick={() => setRemoveTarget(c)}
                            aria-label={`Remove ${c.name}`}
                          >
                            <Trash2 size={12} />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title={
          removeTarget?.state === 'running'
            ? 'Force-Remove Running Container'
            : 'Remove Container'
        }
        message={
          removeTarget
            ? `Remove container "${removeTarget.name}" (${removeTarget.short_id})?`
            : ''
        }
        detail={
          removeTarget?.state === 'running'
            ? 'WARNING: This container is currently running and will be forcefully terminated. Any non-persisted writable container layer data will be permanently lost.'
            : 'Named volumes remain intact unless deleted separately, while container writable layer state will be removed.'
        }
        confirmLabel={removeTarget?.state === 'running' ? 'Force Remove' : 'Remove Container'}
        busy={removing}
        onConfirm={handleConfirmRemove}
        onCancel={() => setRemoveTarget(null)}
      />
    </div>
  );
}
