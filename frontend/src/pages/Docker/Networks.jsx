import { AlertTriangle, Eye, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  createDockerNetwork,
  fetchDockerNetworks,
  inspectDockerNetwork,
  removeDockerNetwork,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './Networks.css';

export function NetworksPage() {
  const [networks, setNetworks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDriver, setNewDriver] = useState('bridge');
  const [newSubnet, setNewSubnet] = useState('');
  const [creating, setCreating] = useState(false);

  const [inspectDetail, setInspectDetail] = useState(null);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [removeConnected, setRemoveConnected] = useState([]);
  const [removing, setRemoving] = useState(false);

  const reload = async () => {
    setLoading(true);
    try {
      const items = await fetchDockerNetworks();
      setNetworks(items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to list networks.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchDockerNetworks()
      .then((items) => {
        if (!active) return;
        setNetworks(items);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to list networks.');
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
      await createDockerNetwork({
        name: newName.trim(),
        driver: newDriver,
        subnet: newSubnet.trim() || null,
      });
      setNewName('');
      setNewSubnet('');
      setShowCreate(false);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create network.');
    } finally {
      setCreating(false);
    }
  };

  const handleInspect = async (id) => {
    try {
      const det = await inspectDockerNetwork(id);
      setInspectDetail(det);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect network.');
    }
  };

  const handlePrepareRemove = async (net) => {
    setRemoveTarget(net);
    try {
      const det = await inspectDockerNetwork(net.id);
      setRemoveConnected(det.connected_containers || []);
    } catch {
      setRemoveConnected([]);
    }
  };

  const handleConfirmRemove = async () => {
    if (!removeTarget) return;
    setRemoving(true);
    setError(null);
    try {
      await removeDockerNetwork(removeTarget.id, true);
      setRemoveTarget(null);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove network.');
      setRemoveTarget(null);
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="ds-docker-networks">
      <DockerNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={reload} disabled={loading}>
              <RefreshCw size={13} />
              <span>Refresh</span>
            </Button>
            <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
              <Plus size={13} />
              <span>Create Network</span>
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

      <Card title="Docker Networks" subtitle={`${networks.length} network${networks.length === 1 ? '' : 's'}`}>
        {loading ? (
          <div className="ds-empty-state">Loading Docker networks...</div>
        ) : networks.length === 0 ? (
          <div className="ds-empty-state">No Docker networks found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Driver</th>
                  <th>Scope</th>
                  <th>ID</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {networks.map((n) => (
                  <tr key={n.id}>
                    <td className="mono">{n.name}</td>
                    <td>
                      <Badge variant="muted">{n.driver}</Badge>
                    </td>
                    <td className="mono">{n.scope}</td>
                    <td className="mono">{n.short_id}</td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleInspect(n.id)}
                          aria-label={`Inspect network ${n.name}`}
                        >
                          <Eye size={12} />
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handlePrepareRemove(n)}
                          aria-label={`Remove network ${n.name}`}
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

      <Modal open={showCreate} title="Create Docker Network" onClose={() => setShowCreate(false)} maxWidth={460}>
        <form className="ds-form" onSubmit={handleCreate}>
          <div className="ds-form__field">
            <label htmlFor="net-name">Network Name</label>
            <input
              id="net-name"
              type="text"
              className="ds-input mono"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="devstation_mesh"
              required
            />
          </div>
          <div className="ds-form__grid">
            <div className="ds-form__field">
              <label htmlFor="net-driver">Driver</label>
              <select
                id="net-driver"
                className="ds-input mono"
                value={newDriver}
                onChange={(e) => setNewDriver(e.target.value)}
              >
                <option value="bridge">bridge</option>
                <option value="host">host</option>
                <option value="none">none</option>
                <option value="overlay">overlay</option>
              </select>
            </div>
            <div className="ds-form__field">
              <label htmlFor="net-subnet">Subnet (optional CIDR)</label>
              <input
                id="net-subnet"
                type="text"
                className="ds-input mono"
                value={newSubnet}
                onChange={(e) => setNewSubnet(e.target.value)}
                placeholder="172.28.0.0/16"
              />
            </div>
          </div>
          <div className="ds-form__actions">
            <Button variant="secondary" size="sm" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" disabled={creating}>
              {creating ? 'Creating...' : 'Create Network'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(inspectDetail)}
        title={inspectDetail ? `Network: ${inspectDetail.name}` : 'Network Inspector'}
        onClose={() => setInspectDetail(null)}
        maxWidth={600}
      >
        {inspectDetail && (
          <dl className="ds-kv-list">
            <div className="ds-kv-list__row">
              <dt>Driver / Scope</dt>
              <dd className="mono">
                {inspectDetail.driver} ({inspectDetail.scope})
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>IPAM Subnets</dt>
              <dd className="mono">
                {inspectDetail.ipam.length
                  ? inspectDetail.ipam.map((i) => `${i.subnet || ''} gw ${i.gateway || ''}`).join('; ')
                  : '—'}
              </dd>
            </div>
            <div className="ds-kv-list__row">
              <dt>Connected Containers</dt>
              <dd className="mono">
                {inspectDetail.connected_containers.length
                  ? inspectDetail.connected_containers
                      .map((c) => `${c.name || c.id} (${c.ipv4_address || 'no IP'})`)
                      .join(', ')
                  : 'None'}
              </dd>
            </div>
          </dl>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title="Remove Docker Network"
        message={removeTarget ? `Remove network "${removeTarget.name}"?` : ''}
        detail={
          removeConnected.length > 0
            ? `WARNING: Connected container(s) (${removeConnected
                .map((c) => c.name || c.id)
                .join(', ')}) must be disconnected or stopped first; active containers are never silently disconnected.`
            : 'Containers on this network will no longer communicate via this network name.'
        }
        confirmLabel="Remove Network"
        busy={removing}
        onConfirm={handleConfirmRemove}
        onCancel={() => setRemoveTarget(null)}
      />
    </div>
  );
}
