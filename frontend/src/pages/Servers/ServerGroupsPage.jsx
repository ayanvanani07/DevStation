import { ArrowLeft, Play, Plus, Square, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { useLiveEvents } from '../../hooks/useLiveEvents';
import { normalizeApiError } from '../../services/apiClient';
import {
  createServerGroup,
  deleteServerGroup,
  fetchLocalServers,
  fetchServerGroups,
  startServerGroup,
  stopServerGroup,
} from '../../services/terminalServerService';
import './Servers.css';

export function ServerGroupsPage() {
  const [groups, setGroups] = useState([]);
  const [servers, setServers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [executionResult, setExecutionResult] = useState(null);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [selectedIds, setSelectedIds] = useState([]);
  const [confirmDelete, setConfirmDelete] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([fetchServerGroups(), fetchLocalServers()])
      .then(([grpList, srvList]) => {
        if (!active) return;
        setGroups(grpList || []);
        setServers(srvList || []);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(normalizeApiError(err));
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useLiveEvents((msg) => {
    if (msg?.type?.startsWith('server.')) {
      Promise.all([fetchServerGroups(), fetchLocalServers()])
        .then(([grpList, srvList]) => {
          setGroups(grpList || []);
          setServers(srvList || []);
        })
        .catch(() => {});
    }
  });

  function toggleServerSelection(serverId) {
    setSelectedIds((prev) =>
      prev.includes(serverId) ? prev.filter((id) => id !== serverId) : [...prev, serverId]
    );
  }

  async function handleCreateGroup(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setError(null);
    try {
      const members = selectedIds.map((id, idx) => ({
        server_id: id,
        startup_order: idx + 1,
        depends_on_server_id: idx > 0 ? selectedIds[idx - 1] : null,
        wait_for_ready: true,
      }));
      const created = await createServerGroup({
        name: name.trim(),
        description: description.trim() || null,
        members,
      });
      setGroups((prev) => [...prev, created]);
      setName('');
      setDescription('');
      setSelectedIds([]);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleRunGroup(groupId, action) {
    setError(null);
    setExecutionResult(null);
    try {
      const res =
        action === 'start' ? await startServerGroup(groupId) : await stopServerGroup(groupId);
      setExecutionResult(res);
      const updated = await fetchServerGroups();
      setGroups(updated || []);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  return (
    <div className="ds-servers-page">
      <div className="ds-page-header">
        <div>
          <Link to="/servers" className="ds-muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <ArrowLeft size={13} /> Back to Local Servers
          </Link>
          <h1 className="ds-page-title">Server Groups & Dependency Stacks</h1>
          <p className="ds-page-subtitle">
            Orchestrate ordered server startups where dependent services wait for prerequisite readiness.
          </p>
        </div>
      </div>

      {error && <div className="ds-banner ds-banner--error">{error}</div>}

      {executionResult && (
        <div className={`ds-banner ${executionResult.success ? 'ds-banner--info' : 'ds-banner--error'}`}>
          <strong>{executionResult.group_name} ({executionResult.action}):</strong>{' '}
          {executionResult.started_servers.length > 0 && `Started: ${executionResult.started_servers.join(', ')}. `}
          {executionResult.stopped_servers.length > 0 && `Stopped: ${executionResult.stopped_servers.join(', ')}. `}
          {executionResult.failed_server && `Failed at ${executionResult.failed_server}: ${executionResult.error}. `}
          {executionResult.skipped_servers.length > 0 && `Skipped: ${executionResult.skipped_servers.join(', ')}.`}
        </div>
      )}

      <Card title="Create Ordered Server Group">
        <form className="ds-server-form" onSubmit={handleCreateGroup}>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Group Name</span>
              <input
                className="ds-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                placeholder="e.g. Full-Stack Dev Environment"
              />
            </label>
            <label className="ds-field">
              <span>Description</span>
              <input
                className="ds-input"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Optional stack summary"
              />
            </label>
          </div>
          <div>
            <span className="ds-muted">Select servers in dependency startup order (click order sets chain):</span>
            <div className="ds-group-picker">
              {servers.map((srv) => {
                const pos = selectedIds.indexOf(srv.id);
                return (
                  <button
                    type="button"
                    key={srv.id}
                    className={`ds-group-chip ${pos >= 0 ? 'ds-group-chip--active' : ''}`}
                    onClick={() => toggleServerSelection(srv.id)}
                  >
                    {pos >= 0 ? `#${pos + 1} ` : ''}
                    {srv.name}
                  </button>
                );
              })}
            </div>
          </div>
          <div>
            <Button type="submit" variant="primary" size="sm" disabled={!name.trim() || selectedIds.length === 0}>
              <Plus size={14} /> Create Server Group
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton variant="cards" count={2} label="Loading server groups..." />
      ) : (
        <div className="ds-servers-grid">
          {groups.map((grp) => (
            <Card key={grp.id} className="ds-server-card">
              <div className="ds-server-card__top">
                <div>
                  <strong className="ds-server-card__title">{grp.name}</strong>
                  {grp.description && <div className="ds-muted">{grp.description}</div>}
                </div>
                <Badge variant={grp.running_count > 0 ? 'success' : 'neutral'}>
                  {grp.running_count}/{grp.total_count} running
                </Badge>
              </div>
              <ol className="ds-group-members">
                {grp.members.map((m) => (
                  <li key={m.id}>
                    <span>{m.server_name}</span>
                    {m.depends_on_server_name && (
                      <span className="ds-muted"> (waits for {m.depends_on_server_name})</span>
                    )}
                    <Badge variant={m.server_status === 'running' ? 'success' : 'neutral'}>
                      {m.server_status}
                    </Badge>
                  </li>
                ))}
              </ol>
              <div className="ds-server-card__actions">
                <Button variant="primary" size="sm" onClick={() => handleRunGroup(grp.id, 'start')}>
                  <Play size={12} /> Start Group
                </Button>
                <Button variant="secondary" size="sm" onClick={() => handleRunGroup(grp.id, 'stop')}>
                  <Square size={12} /> Stop Group
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(grp)}>
                  <Trash2 size={13} />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmDelete)}
        title="Delete Server Group?"
        message={`Delete group "${confirmDelete?.name || ''}"? Individual server registrations and project files remain untouched.`}
        confirmLabel="Delete Group"
        onCancel={() => setConfirmDelete(null)}
        onConfirm={async () => {
          if (!confirmDelete) return;
          await deleteServerGroup(confirmDelete.id);
          setGroups((prev) => prev.filter((g) => g.id !== confirmDelete.id));
          setConfirmDelete(null);
        }}
      />
    </div>
  );
}
