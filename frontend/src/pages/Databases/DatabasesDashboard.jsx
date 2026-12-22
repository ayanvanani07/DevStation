import {
  AlertTriangle,
  Database,
  Edit2,
  Plug,
  PlugZap,
  Plus,
  Search,
  Terminal,
  Trash2,
  Unplug,
} from 'lucide-react';
import { useMemo, useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { ConnectionFormModal } from '../../components/databases/ConnectionFormModal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  connectDatabase,
  createDatabaseConnection,
  deleteDatabaseConnection,
  disconnectDatabase,
  fetchDatabaseConnections,
  fetchDatabaseDrivers,
  updateDatabaseConnection,
} from '../../services/databaseService';
import './DatabasesDashboard.css';

const ENGINE_FILTERS = [
  { id: 'all', label: 'All Engines' },
  { id: 'sqlite', label: 'SQLite' },
  { id: 'postgresql', label: 'PostgreSQL' },
  { id: 'mysql', label: 'MySQL' },
];

function getStatusVariant(status) {
  if (status === 'connected') return 'success';
  if (status === 'error') return 'error';
  return 'muted';
}

export function DatabasesDashboardPage() {
  const navigate = useNavigate();

  const [connections, setConnections] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [engineFilter, setEngineFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingConn, setEditingConn] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [busyId, setBusyId] = useState(null);

  const reloadAll = async () => {
    const [conns, drvs] = await Promise.all([fetchDatabaseConnections(), fetchDatabaseDrivers()]);
    setConnections(conns);
    setDrivers(drvs);
  };

  useEffect(() => {
    let active = true;
    Promise.all([fetchDatabaseConnections(), fetchDatabaseDrivers()])
      .then(([conns, drvs]) => {
        if (!active) return;
        setConnections(conns);
        setDrivers(drvs);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load database connections.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return connections.filter((c) => {
      if (engineFilter !== 'all' && c.database_type !== engineFilter) return false;
      if (!q) return true;
      return `${c.name} ${c.database_type} ${c.database_name || ''} ${c.host || ''} ${
        c.sqlite_file_path || ''
      }`
        .toLowerCase()
        .includes(q);
    });
  }, [connections, engineFilter, search]);

  const recentConnections = useMemo(
    () => connections.filter((c) => Boolean(c.last_connected_at)).slice(0, 4),
    [connections]
  );

  const handleSaveConnection = async (payload) => {
    setSaving(true);
    try {
      if (editingConn) {
        await updateDatabaseConnection(editingConn.id, payload);
        setEditingConn(null);
      } else {
        const created = await createDatabaseConnection(payload);
        setShowCreateModal(false);
        await reloadAll();
        navigate(`/databases/${created.id}`);
        return;
      }
      await reloadAll();
    } finally {
      setSaving(false);
    }
  };

  const handleConnect = async (connId) => {
    setBusyId(connId);
    setError(null);
    try {
      await connectDatabase(connId);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to connect to database.');
      await reloadAll().catch(() => {});
    } finally {
      setBusyId(null);
    }
  };

  const handleDisconnect = async (connId) => {
    setBusyId(connId);
    setError(null);
    try {
      await disconnectDatabase(connId);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to disconnect database.');
    } finally {
      setBusyId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDatabaseConnection(deleteTarget.id);
      setDeleteTarget(null);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete database connection.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="ds-db-dashboard">
      <div className="ds-db-dashboard__header">
        <div>
          <h1 className="ds-page-title">Database Management</h1>
          <p className="ds-page-subtitle">
            Connect to SQLite, PostgreSQL, and MySQL instances, explore schemas, and execute SQL queries safely.
          </p>
        </div>

        <Button variant="primary" size="md" onClick={() => setShowCreateModal(true)}>
          <Plus size={14} />
          <span>Add Connection</span>
        </Button>
      </div>

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {drivers.length > 0 && (
        <div className="ds-db-drivers-strip">
          {drivers.map((drv) => (
            <div key={drv.database_type} className="ds-db-driver-pill">
              <Database size={13} />
              <span className="ds-db-driver-pill__name">{drv.database_type}</span>
              <Badge variant={drv.available ? 'success' : 'warning'}>
                {drv.available ? drv.driver_version || 'Available' : 'Driver Missing'}
              </Badge>
              {drv.install_hint && (
                <span className="mono ds-db-driver-pill__hint">{drv.install_hint}</span>
              )}
            </div>
          ))}
        </div>
      )}

      {recentConnections.length > 0 && (
        <Card title="Recently Used Connections" subtitle="Quick jump back into recently opened database workspaces.">
          <div className="ds-db-recent-grid">
            {recentConnections.map((conn) => (
              <div key={conn.id} className="ds-db-recent-item">
                <div className="ds-db-recent-item__top">
                  <strong>{conn.name}</strong>
                  <Badge variant="muted">{conn.database_type}</Badge>
                </div>
                <div className="mono ds-db-recent-item__loc">
                  {conn.database_type === 'sqlite'
                    ? conn.sqlite_file_path
                    : `${conn.host}:${conn.port}/${conn.database_name}`}
                </div>
                <div className="ds-table__actions">
                  <Link to={`/databases/${conn.id}`}>
                    <Button variant="secondary" size="sm">
                      Explore
                    </Button>
                  </Link>
                  <Link to={`/databases/${conn.id}/query`}>
                    <Button variant="secondary" size="sm">
                      <Terminal size={12} />
                      <span>SQL Editor</span>
                    </Button>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card
        title="Saved Connections"
        subtitle={`${filtered.length} connection profile${filtered.length === 1 ? '' : 's'}`}
        actions={
          <div className="ds-db-dashboard__filters">
            <select
              className="ds-input"
              value={engineFilter}
              onChange={(e) => setEngineFilter(e.target.value)}
              aria-label="Filter by database engine"
            >
              {ENGINE_FILTERS.map((ef) => (
                <option key={ef.id} value={ef.id}>
                  {ef.label}
                </option>
              ))}
            </select>
            <div className="ds-projects__search-wrap">
              <Search size={13} className="ds-projects__search-icon" />
              <input
                type="search"
                className="ds-input ds-projects__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search connections..."
                aria-label="Search database connections"
              />
            </div>
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading saved database connections...</div>
        ) : filtered.length === 0 ? (
          <div className="ds-empty-state">
            No saved database connections match the current filter. Click &quot;Add Connection&quot; to connect SQLite, PostgreSQL, or MySQL.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Engine</th>
                  <th>Target / Database</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((conn) => (
                  <tr key={conn.id}>
                    <td>
                      <div className="ds-db-conn-name">
                        <Link to={`/databases/${conn.id}`} className="ds-table__link">
                          {conn.name}
                        </Link>
                        {conn.is_read_only && <Badge variant="warning">Read-Only</Badge>}
                      </div>
                      {conn.server_version && (
                        <div className="mono ds-db-conn-sub">{conn.server_version}</div>
                      )}
                      {conn.last_error && (
                        <div className="ds-db-conn-err">{conn.last_error}</div>
                      )}
                    </td>
                    <td>
                      <Badge variant="muted">
                        <span className="mono">{conn.database_type}</span>
                      </Badge>
                    </td>
                    <td className="mono ds-db-conn-target">
                      {conn.database_type === 'sqlite'
                        ? conn.sqlite_file_path
                        : `${conn.host}:${conn.port}/${conn.database_name}`}
                    </td>
                    <td>
                      <Badge variant={getStatusVariant(conn.status)}>{conn.status}</Badge>
                    </td>
                    <td>
                      <div className="ds-table__actions">
                        {conn.status === 'connected' ? (
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={busyId === conn.id}
                            onClick={() => handleDisconnect(conn.id)}
                          >
                            <Unplug size={12} />
                            <span>Disconnect</span>
                          </Button>
                        ) : (
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={busyId === conn.id}
                            onClick={() => handleConnect(conn.id)}
                          >
                            {conn.status === 'error' ? <PlugZap size={12} /> : <Plug size={12} />}
                            <span>{conn.status === 'error' ? 'Reconnect' : 'Connect'}</span>
                          </Button>
                        )}
                        <Link to={`/databases/${conn.id}`}>
                          <Button variant="secondary" size="sm">
                            Explore
                          </Button>
                        </Link>
                        <Link to={`/databases/${conn.id}/query`}>
                          <Button variant="secondary" size="sm">
                            <Terminal size={12} />
                            <span>Query</span>
                          </Button>
                        </Link>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setEditingConn(conn)}
                          aria-label={`Edit ${conn.name}`}
                        >
                          <Edit2 size={12} />
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setDeleteTarget(conn)}
                          aria-label={`Delete ${conn.name}`}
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
        open={showCreateModal || Boolean(editingConn)}
        title={editingConn ? `Edit Connection: ${editingConn.name}` : 'Add Database Connection'}
        subtitle="Test connectivity safely before saving. Database passwords are encrypted via Windows DPAPI."
        onClose={() => {
          setShowCreateModal(false);
          setEditingConn(null);
        }}
        maxWidth={680}
      >
        <ConnectionFormModal
          initial={editingConn}
          onSubmit={handleSaveConnection}
          onCancel={() => {
            setShowCreateModal(false);
            setEditingConn(null);
          }}
          saving={saving}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Database Connection"
        message={
          deleteTarget ? `Remove saved connection "${deleteTarget.name}" from DevStation?` : ''
        }
        detail="SQLite files and external databases are never deleted from disk; only the saved profile, encrypted password, and query history for this profile are removed."
        confirmLabel="Delete Connection"
        busy={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
