import { AlertTriangle, Download, Eye, RefreshCw, Search, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  fetchDockerImages,
  inspectDockerImage,
  pullDockerImage,
  removeDockerImage,
} from '../../services/dockerService';
import { DockerNav } from './DockerNav';
import './Images.css';

export function ImagesPage() {
  const [images, setImages] = useState([]);
  const [search, setSearch] = useState('');
  const [pullRef, setPullRef] = useState('');
  const [pulling, setPulling] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [inspectDetail, setInspectDetail] = useState(null);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [removeRefs, setRemoveRefs] = useState([]);
  const [removing, setRemoving] = useState(false);

  const reload = async (q = search) => {
    setLoading(true);
    try {
      const items = await fetchDockerImages(q);
      setImages(items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to list local images.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchDockerImages(search)
      .then((items) => {
        if (!active) return;
        setImages(items);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to list local images.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search]);

  const handlePull = async (e) => {
    e.preventDefault();
    if (!pullRef.trim()) return;
    setPulling(true);
    setError(null);
    try {
      await pullDockerImage(pullRef.trim());
      setPullRef('');
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Image pull failed.');
    } finally {
      setPulling(false);
    }
  };

  const handleOpenInspect = async (id) => {
    try {
      const det = await inspectDockerImage(id);
      setInspectDetail(det);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect image.');
    }
  };

  const handlePrepareRemove = async (img) => {
    setRemoveTarget(img);
    try {
      const det = await inspectDockerImage(img.id);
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
      await removeDockerImage(removeTarget.id, { force: false, confirmRemove: true });
      setRemoveTarget(null);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove image.');
      setRemoveTarget(null);
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="ds-docker-images">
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

      <Card title="Pull Image" subtitle="Download an explicit image reference from a configured container registry.">
        <form className="ds-docker-pull-form" onSubmit={handlePull}>
          <input
            type="text"
            className="ds-input mono"
            value={pullRef}
            onChange={(e) => setPullRef(e.target.value)}
            placeholder="alpine:3.20 or postgres:16-alpine"
            aria-label="Pull image reference"
            required
          />
          <Button type="submit" variant="primary" size="md" disabled={pulling || !pullRef.trim()}>
            <Download size={14} />
            <span>{pulling ? 'Pulling...' : 'Pull Image'}</span>
          </Button>
        </form>
      </Card>

      <Card
        title="Local Images"
        subtitle={`${images.length} local image${images.length === 1 ? '' : 's'}`}
        action={
          <div className="ds-projects__search-wrap">
            <Search size={13} className="ds-projects__search-icon" />
            <input
              type="search"
              className="ds-input ds-projects__search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search repository, tag, ID..."
              aria-label="Search Docker images"
            />
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading Docker images...</div>
        ) : images.length === 0 ? (
          <div className="ds-empty-state">No local Docker images found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Repository</th>
                  <th>Tag</th>
                  <th>Image ID</th>
                  <th>Size</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {images.map((img) => (
                  <tr key={`${img.id}-${img.repository}-${img.tag}`}>
                    <td className="mono">{img.repository}</td>
                    <td>
                      <Badge variant="muted">
                        <span className="mono">{img.tag}</span>
                      </Badge>
                    </td>
                    <td className="mono">{img.short_id}</td>
                    <td className="mono">{img.size}</td>
                    <td className="mono">{img.created_since || img.created_at || '—'}</td>
                    <td>
                      <div className="ds-table__actions">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleOpenInspect(img.id)}
                          aria-label={`Inspect ${img.repository}:${img.tag}`}
                        >
                          <Eye size={12} />
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handlePrepareRemove(img)}
                          aria-label={`Remove ${img.repository}:${img.tag}`}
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

      <Modal
        open={Boolean(inspectDetail)}
        title={inspectDetail ? `Image ${inspectDetail.short_id}` : 'Image Inspector'}
        onClose={() => setInspectDetail(null)}
        maxWidth={680}
      >
        {inspectDetail && (
          <div className="ds-form">
            <dl className="ds-kv-list">
              <div className="ds-kv-list__row">
                <dt>Tags</dt>
                <dd className="mono">{inspectDetail.repo_tags.join(', ') || '—'}</dd>
              </div>
              <div className="ds-kv-list__row">
                <dt>OS / Arch</dt>
                <dd className="mono">
                  {inspectDetail.os || '—'} / {inspectDetail.architecture || '—'}
                </dd>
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

            <div className="ds-section-heading">Layers ({inspectDetail.layers.length})</div>
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Created By</th>
                    <th>Size</th>
                  </tr>
                </thead>
                <tbody>
                  {inspectDetail.layers.slice(0, 20).map((l, i) => (
                    <tr key={`layer-${i}`}>
                      <td className="mono ds-docker-layer-cmd">{l.created_by || '—'}</td>
                      <td className="mono">{l.size || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title="Remove Docker Image"
        message={
          removeTarget
            ? `Remove image "${removeTarget.repository}:${removeTarget.tag}" (${removeTarget.short_id})?`
            : ''
        }
        detail={
          removeRefs.length > 0
            ? `WARNING: Referenced by existing container(s): ${removeRefs
                .map((c) => c.name || c.id)
                .join(', ')}. Removal will be blocked unless containers are removed first.`
            : 'This removes the image from local Engine storage.'
        }
        confirmLabel="Remove Image"
        busy={removing}
        onConfirm={handleConfirmRemove}
        onCancel={() => setRemoveTarget(null)}
      />
    </div>
  );
}
