import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Edit2,
  Layers,
  Lock,
  Plug,
  PlugZap,
  Plus,
  RotateCcw,
  Search,
  Terminal,
  Trash2,
  Unplug,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { ConnectionFormModal } from '../../components/databases/ConnectionFormModal';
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
  { id: 'all', label: 'All' },
  { id: 'sqlite', label: 'SQLite' },
  { id: 'postgresql', label: 'PostgreSQL' },
  { id: 'mysql', label: 'MySQL' },
];

function getEngineClass(type) {
  const t = String(type || '').toLowerCase();
  if (t === 'sqlite') return 'is-sqlite';
  if (t === 'postgresql') return 'is-postgresql';
  if (t === 'mysql') return 'is-mysql';
  return '';
}

function getStatusClass(status) {
  if (status === 'connected') return 'is-connected';
  if (status === 'error') return 'is-error';
  return '';
}

function formatTarget(conn) {
  return conn.database_type === 'sqlite'
    ? conn.sqlite_file_path
    : `${conn.host}:${conn.port}/${conn.database_name}`;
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
    const [conns, drvs] = await Promise.all([
      fetchDatabaseConnections(),
      fetchDatabaseDrivers(),
    ]);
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
          setError(
            err instanceof Error ? err.message : 'Unable to load database connections.'
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const stats = useMemo(() => {
    const connected = connections.filter((c) => c.status === 'connected').length;
    const errored = connections.filter((c) => c.status === 'error').length;
    const readOnly = connections.filter((c) => Boolean(c.is_read_only)).length;
    const availableDrivers = drivers.filter((d) => d.available).length;
    return {
      total: connections.length,
      connected,
      errored,
      readOnly,
      availableDrivers,
      totalDrivers: drivers.length,
    };
  }, [connections, drivers]);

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

  const hasFilters = Boolean(search.trim() || engineFilter !== 'all');

  const handleClearFilters = () => {
    setSearch('');
    setEngineFilter('all');
  };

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
            Connect to SQLite, PostgreSQL, and MySQL instances, explore schemas, and execute SQL
            queries safely.
          </p>
        </div>

        <Button variant="primary" size="md" onClick={() => setShowCreateModal(true)}>
          <Plus size={14} />
          <span>Add Connection</span>
        </Button>
      </div>

      {error && (
        <div className="ds-db-banner" role="alert">
          <span className="ds-db-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
          <button
            type="button"
            className="ds-db-banner__close"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
          >
            <X size={14} />
          </button>
        </div>
      )}

      {!loading && (
        <div className="ds-db-stats">
          <div className="ds-db-stat is-info">
            <div className="ds-db-stat__body">
              <span className="ds-db-stat__label">Connections</span>
              <span className="ds-db-stat__value">{stats.total}</span>
              <span className="ds-db-stat__sub">Saved profiles</span>
            </div>
            <span className="ds-db-stat__icon" aria-hidden="true">
              <Database size={17} />
            </span>
          </div>

          <div
            className={`ds-db-stat ${
              stats.errored > 0 ? 'is-err' : stats.connected > 0 ? 'is-ok' : ''
            }`}
          >
            <div className="ds-db-stat__body">
              <span className="ds-db-stat__label">Connected</span>
              <span className="ds-db-stat__value">{stats.connected}</span>
              <span className="ds-db-stat__sub">
                {stats.errored > 0
                  ? `${stats.errored} error${stats.errored === 1 ? '' : 's'}`
                  : 'Active sessions'}
              </span>
            </div>
            <span className="ds-db-stat__icon" aria-hidden="true">
              <CheckCircle2 size={17} />
            </span>
          </div>

          <div className={`ds-db-stat ${stats.readOnly > 0 ? 'is-warn' : ''}`}>
            <div className="ds-db-stat__body">
              <span className="ds-db-stat__label">Read-Only</span>
              <span className="ds-db-stat__value">{stats.readOnly}</span>
              <span className="ds-db-stat__sub">Protected profiles</span>
            </div>
            <span className="ds-db-stat__icon" aria-hidden="true">
              <Lock size={17} />
            </span>
          </div>

          <div
            className={`ds-db-stat ${
              stats.totalDrivers > 0 && stats.availableDrivers === stats.totalDrivers
                ? 'is-ok'
                : 'is-warn'
            }`}
          >
            <div className="ds-db-stat__body">
              <span className="ds-db-stat__label">Drivers Ready</span>
              <span className="ds-db-stat__value">
                {stats.availableDrivers} / {stats.totalDrivers}
              </span>
              <span className="ds-db-stat__sub">Local engine adapters</span>
            </div>
            <span className="ds-db-stat__icon" aria-hidden="true">
              <Layers size={17} />
            </span>
          </div>
        </div>
      )}

      {drivers.length > 0 && (
        <div className="ds-db-drivers-strip" aria-label="Database driver status">
          {drivers.map((drv) => (
            <div
              key={drv.database_type}
              className={`ds-db-driver-pill ${drv.available ? 'is-available' : 'is-missing'}`}
            >
              <Database size={13} aria-hidden="true" />
              <span className="ds-db-driver-pill__name">{drv.database_type}</span>
              <span
                className={`ds-db-driver-pill__ver ${drv.available ? '' : 'is-missing'}`}
              >
                <span className="ds-db-driver-pill__dot" aria-hidden="true" />
                {drv.available ? drv.driver_version || 'Available' : 'Driver Missing'}
              </span>
              {drv.install_hint && (
                <code className="mono ds-db-driver-pill__hint">{drv.install_hint}</code>
              )}
            </div>
          ))}
        </div>
      )}

      {recentConnections.length > 0 && (
        <Card
          title="Recently Used Connections"
          subtitle="Quick jump back into recently opened database workspaces."
        >
          <div className="ds-db-recent-grid">
            {recentConnections.map((conn) => {
              const target = formatTarget(conn);
              return (
                <div key={conn.id} className="ds-db-recent-item">
                  <div className="ds-db-recent-item__top">
                    <span className="ds-db-recent-item__title">
                      <span
                        className={`ds-db-recent-item__dot ${getStatusClass(conn.status)}`}
                        aria-hidden="true"
                      />
                      <span title={conn.name}>{conn.name}</span>
                    </span>
                    <span className={`ds-db-engine-pill ${getEngineClass(conn.database_type)}`}>
                      {conn.database_type}
                    </span>
                  </div>
                  <div className="mono ds-db-recent-item__loc" title={target}>
                    {target}
                  </div>
                  <div className="ds-db-recent-item__actions">
                    <Link to={`/databases/${conn.id}`}>
                      <Button variant="secondary" size="sm">
                        Explore
                      </Button>
                    </Link>
                    <Link to={`/databases/${conn.id}/query`}>
                      <Button variant="primary" size="sm">
                        <Terminal size={12} />
                        <span>SQL Editor</span>
                      </Button>
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      <Card
        title="Saved Connections"
        subtitle={`${filtered.length} connection profile${filtered.length === 1 ? '' : 's'}`}
      >
        <div className="ds-db-toolbar">
          <div className="ds-db-search-wrap">
            <Search size={13} className="ds-db-search-icon" aria-hidden="true" />
            <input
              type="text"
              className="ds-input ds-db-search-input"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search connections by name, host, or path..."
              aria-label="Search database connections"
            />
            {search && (
              <button
                type="button"
                className="ds-db-search-clear"
                onClick={() => setSearch('')}
                aria-label="Clear search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="ds-db-toolbar__controls">
            <div className="ds-db-segmented" role="group" aria-label="Filter by database engine">
              {ENGINE_FILTERS.map((ef) => (
                <button
                  key={ef.id}
                  type="button"
                  className={`ds-db-seg-btn ${engineFilter === ef.id ? 'is-active' : ''}`}
                  onClick={() => setEngineFilter(ef.id)}
                  aria-pressed={engineFilter === ef.id}
                >
                  {ef.label}
                </button>
              ))}
            </div>

            {hasFilters && (
              <Button variant="ghost" size="sm" onClick={handleClearFilters}>
                <RotateCcw size={12} />
                <span>Clear</span>
              </Button>
            )}

            {!loading && (
              <span className="ds-db-count">
                {filtered.length === connections.length
                  ? `${connections.length} total`
                  : `${filtered.length} / ${connections.length}`}
              </span>
            )}
          </div>
        </div>

        {loading ? (
          <div className="ds-db-skeleton-stack" aria-label="Loading saved database connections">
            <div className="ds-db-skeleton-row" />
            <div className="ds-db-skeleton-row" />
            <div className="ds-db-skeleton-row" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="ds-db-empty">
            <span className="ds-db-empty__icon" aria-hidden="true">
              <Database size={20} />
            </span>
            <h3>
              {connections.length === 0
                ? 'No Database Connections Yet'
                : 'No Matching Connections'}
            </h3>
            <p>
              {connections.length === 0
                ? 'Add a local SQLite file or connect to PostgreSQL / MySQL to inspect schemas and run queries.'
                : 'No saved database connections match your current search or engine filter.'}
            </p>
            {connections.length === 0 ? (
              <Button variant="primary" size="sm" onClick={() => setShowCreateModal(true)}>
                <Plus size={13} />
                <span>Add Connection</span>
              </Button>
            ) : (
              <Button variant="secondary" size="sm" onClick={handleClearFilters}>
                <RotateCcw size={13} />
                <span>Clear Filters</span>
              </Button>
            )}
          </div>
        ) : (
          <div className="ds-db-table-scroll">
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
                {filtered.map((conn) => {
                  const target = formatTarget(conn);
                  return (
                    <tr key={conn.id} className="ds-db-table-row">
                      <td>
                        <div className="ds-db-conn-name">
                          <Link to={`/databases/${conn.id}`} className="ds-table__link">
                            {conn.name}
                          </Link>
                          {conn.is_read_only && (
                            <span className="ds-db-readonly-pill">
                              <Lock size={10} aria-hidden="true" />
                              Read-Only
                            </span>
                          )}
                        </div>
                        {conn.server_version && (
                          <div className="mono ds-db-conn-sub">{conn.server_version}</div>
                        )}
                        {conn.last_error && (
                          <div className="ds-db-conn-err">
                            <AlertTriangle size={11} aria-hidden="true" />
                            <span>{conn.last_error}</span>
                          </div>
                        )}
                      </td>
                      <td>
                        <span
                          className={`ds-db-engine-pill ${getEngineClass(conn.database_type)}`}
                        >
                          {conn.database_type}
                        </span>
                      </td>
                      <td className="mono ds-db-conn-target" title={target}>
                        {target}
                      </td>
                      <td>
                        <span className={`ds-db-status-pill ${getStatusClass(conn.status)}`}>
                          <span className="ds-db-status-pill__dot" aria-hidden="true" />
                          {conn.status}
                        </span>
                      </td>
                      <td>
                        <div className="ds-db-row-actions">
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
                              {conn.status === 'error' ? (
                                <PlugZap size={12} />
                              ) : (
                                <Plug size={12} />
                              )}
                              <span>
                                {conn.status === 'error' ? 'Reconnect' : 'Connect'}
                              </span>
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
                            variant="ghost"
                            size="sm"
                            onClick={() => setEditingConn(conn)}
                            aria-label={`Edit ${conn.name}`}
                            title="Edit connection"
                          >
                            <Edit2 size={12} />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ds-db-delete-btn"
                            onClick={() => setDeleteTarget(conn)}
                            aria-label={`Delete ${conn.name}`}
                            title="Delete connection"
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

      <Modal
        open={showCreateModal || Boolean(editingConn)}
        title={
          editingConn ? `Edit Connection: ${editingConn.name}` : 'Add Database Connection'
        }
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
