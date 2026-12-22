import { AlertTriangle, Eye, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createDockerVolume,
  fetchDockerVolumes,
  inspectDockerVolume,
  removeDockerVolume,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './Volumes.css';

export function VolumesPage() {
  const [volumes, setVolumes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDriver, setNewDriver] = useState('local');
  const [creating, setCreating] = useState(false);

  const [inspectDetail, setInspectDetail] = useState(null);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [removeRefs, setRemoveRefs] = useState([]);
  const [removing, setRemoving] = useState(false);

  const reload = async () => {
    setLoading(true);
    try {
      const items = await fetchDockerVolumes();
      setVolumes(items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to list volumes.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchDockerVolumes()
      .then((items) => {
        if (!active) return;
        setVolumes(items);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to list volumes.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await createDockerVolume({ name: newName.trim(), driver: newDriver.trim() || 'local' });
      setNewName('');
      setShowCreate(false);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create volume.');
    } finally {
      setCreating(false);
    }
  };

  const handleInspect = async (name) => {
    try {
      const det = await inspectDockerVolume(name);
      setInspectDetail(det);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect volume.');
    }
  };

  const handlePrepareRemove = async (vol) => {
    setRemoveTarget(vol);
    try {
      const det = await inspectDockerVolume(vol.name);
      setRemoveRefs(det.associated_containers || []);
    } catch {
      setRemoveRefs([]);
    }
  };

  const handleConfirmRemove = async () => {
    if (!removeTarget) return;
    setRemoving(true);
    setError(null);
    try {
      await removeDockerVolume(removeTarget.name, { confirmPermanentDataLoss: true });
      setRemoveTarget(null);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove volume.');
      setRemoveTarget(null);
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="ds-docker-volumes">
      <DockerNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={reload} disabled={loading}>
              <RefreshCw size={13} />
              <span>Refresh</span>
            </Button>
            <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
              <Plus size={13} />
              <span>Create Volume</span>
            </Button>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card title="Docker Volumes" subtitle={`${volumes.length} volume${volumes.length === 1 ? '' : 's'}`}>
        {loading ? (
          <div className="ds-empty-state">Loading Docker volumes...</div>
        ) : volumes.length === 0 ? (
          <div className="ds-empty-state">No Docker volumes found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Driver</th>
                  <th>Mountpoint</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {volumes.map((v) => (
                  <tr key={v.name}>
                    <td className="mono">{v.name}</td>
                    <td>
                      <Badge variant="muted">{v.driver}</Badge>
                    </td>
                    <td className="mono ds-docker-mount">{v.mountpoint || '—'}</td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleInspect(v.name)}
                          aria-label={`Inspect volume ${v.name}`}
                        >
                          <Eye size={12} />
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handlePrepareRemove(v)}
                          aria-label={`Remove volume ${v.name}`}
                        >
                          <Trash2 size={12} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={showCreate} title="Create Docker Volume" onClose={() => setShowCreate(false)} maxWidth={440}>
        <form className="ds-form" onSubmit={handleCreate}>
          <div className="ds-form__field">
            <label htmlFor="vol-name">Volume Name</label>
            <input
              id="vol-name"
              type="text"
              className="ds-input mono"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="pgdata_dev"
              required
            />
          </div>
          <div className="ds-form__field">
            <label htmlFor="vol-driver">Driver</label>
            <input
              id="vol-driver"
              type="text"
              className="ds-input mono"
              value={newDriver}
              onChange={(e) => setNewDriver(e.target.value)}
            />
          </div>
          <div className="ds-form__actions">
            <Button variant="secondary" size="sm" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" disabled={creating}>
              {creating ? 'Creating...' : 'Create Volume'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(inspectDetail)}
        title={inspectDetail ? `Volume: ${inspectDetail.name}` : 'Volume Inspector'}
        onClose={() => setInspectDetail(null)}
        maxWidth={560}
      >
        {inspectDetail && (
          <dl className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Driver / Scope</dt>
              <dd className="mono">
                {inspectDetail.driver} ({inspectDetail.scope || 'local'})
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Mountpoint</dt>
              <dd className="mono">{inspectDetail.mountpoint || '—'}</dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Associated Containers</dt>
              <dd className="mono">
                {inspectDetail.associated_containers.length
                  ? inspectDetail.associated_containers.map((c) => c.name || c.id).join(', ')
                  : 'None'}
              </dd>
            </div>
          </dl>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title="Permanently Delete Volume"
        message={removeTarget ? `Delete volume "${removeTarget.name}" permanently?` : ''}
        detail={
          removeRefs.length > 0
            ? `WARNING: Volume is attached to container(s): ${removeRefs
                .map((c) => c.name || c.id)
                .join(', ')}. Removing a volume permanently destroys all stored data.`
            : 'WARNING: Deleting a Docker volume permanently destroys all persistent data stored inside it. This action cannot be undone.'
        }
        confirmLabel="Confirm Permanent Deletion"
        busy={removing}
        onConfirm={handleConfirmRemove}
        onCancel={() => setRemoveTarget(null)}
      />
    </div>
  );
}
