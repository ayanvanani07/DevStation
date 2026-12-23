import {
  AlertTriangle,
  ArrowLeft,
  Bookmark,
  Clock,
  Eraser,
  Folder,
  Lock,
  PanelRightClose,
  PanelRightOpen,
  Play,
  Plug,
  Plus,
  Save,
  Search,
  Sparkles,
  Square,
  Terminal,
  Trash2,
  Unplug,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { QueryResultsViewer } from '../../components/databases/QueryResultsViewer';
import { SchemaExplorerTree } from '../../components/databases/SchemaExplorerTree';
import { SqlEditor } from '../../components/databases/SqlEditor';
import { TableInspectorPanel } from '../../components/databases/TableInspectorPanel';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import {
  cancelDatabaseQuery,
  clearDatabaseHistory,
  connectDatabase,
  createSavedQuery,
  deleteDatabaseHistoryEntry,
  deleteSavedQuery,
  disconnectDatabase,
  executeDatabaseQuery,
  fetchDatabaseConnection,
  fetchDatabaseConnections,
  fetchDatabaseHistory,
  fetchDatabaseSchemas,
  fetchDatabaseTables,
  fetchSavedQueries,
  formatSqlQuery,
  inspectDatabaseTable,
  updateSavedQuery,
} from '../../services/databaseService';
import './DatabaseWorkspace.css';

function getDurationClass(ms) {
  const num = Number(ms);
  if (Number.isNaN(num)) return '';
  if (num < 100) return 'ds-db-dur-fast';
  if (num <= 500) return 'ds-db-dur-med';
  return 'ds-db-dur-slow';
}

function SaveQueryForm({ initial, activeSql, connectionId, onSave, onCancel, saving }) {
  const [name, setName] = useState(initial?.name || '');
  const [folderName, setFolderName] = useState(initial?.folder_name || 'General');
  const [description, setDescription] = useState(initial?.description || '');
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Query name is required.');
      return;
    }
    setError(null);
    await onSave({
      id: initial?.id || null,
      name: name.trim(),
      folder_name: folderName.trim() || 'General',
      description: description.trim() || null,
      query_text: activeSql,
      connection_id: connectionId,
    });
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {error && (
        <div className="ds-db-ws-banner" role="alert">
          <span className="ds-db-ws-banner__main">
            <AlertTriangle size={14} />
            <span>{error}</span>
          </span>
        </div>
      )}
      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="saved-sql-name">Query Name</label>
          <input
            id="saved-sql-name"
            type="text"
            className="ds-input"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="List Recent Users"
            required
          />
        </div>
        <div className="ds-form__field">
          <label htmlFor="saved-sql-folder">Folder</label>
          <input
            id="saved-sql-folder"
            type="text"
            className="ds-input"
            value={folderName}
            onChange={(e) => setFolderName(e.target.value)}
            placeholder="General"
            required
          />
        </div>
      </div>

      <div className="ds-form__field">
        <label htmlFor="saved-sql-desc">Description</label>
        <input
          id="saved-sql-desc"
          type="text"
          className="ds-input"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Optional description of what this query inspects"
        />
      </div>

      {activeSql.trim() && (
        <div className="ds-form__field">
          <label>SQL Preview</label>
          <pre className="ds-db-save-preview mono">{activeSql}</pre>
        </div>
      )}

      <div className="ds-form__actions">
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="sm" disabled={saving}>
          {saving ? 'Saving...' : initial ? 'Update Saved Query' : 'Save Query'}
        </Button>
      </div>
    </form>
  );
}

export function DatabaseWorkspacePage() {
  const { connectionId } = useParams();
  const numericConnId = Number(connectionId);
  const location = useLocation();
  const navigate = useNavigate();

  const [allConnections, setAllConnections] = useState([]);
  const [connection, setConnection] = useState(null);
  const [schemas, setSchemas] = useState([]);
  const [activeSchema, setActiveSchema] = useState('');
  const [tables, setTables] = useState([]);
  const [tableSearch, setTableSearch] = useState('');
  const [selectedTable, setSelectedTable] = useState(null);
  const [tableDetail, setTableDetail] = useState(null);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [explorerLoading, setExplorerLoading] = useState(true);

  const [savedQueries, setSavedQueries] = useState([]);
  const [savedSearch, setSavedSearch] = useState('');
  const [historyEntries, setHistoryEntries] = useState([]);
  const [historySearch, setHistorySearch] = useState('');

  const [mainView, setMainView] = useState('editor');
  const [showInfoPanel, setShowInfoPanel] = useState(
    () => !location.pathname.endsWith('/query')
  );

  const [tabs, setTabs] = useState([
    {
      id: 'tab-1',
      title: 'Query 1',
      sql: '',
      savedQueryId: null,
      result: null,
      error: null,
    },
  ]);
  const [activeTabId, setActiveTabId] = useState('tab-1');
  const [timeoutSec, setTimeoutSec] = useState(15);
  const [maxRows, setMaxRows] = useState(1000);
  const [pageSize, setPageSize] = useState(100);
  const [executing, setExecuting] = useState(false);

  const [workspaceError, setWorkspaceError] = useState(null);
  const [saveModalState, setSaveModalState] = useState(null);
  const [savingQuery, setSavingQuery] = useState(false);
  const [pendingConfirm, setPendingConfirm] = useState(null);
  const [confirmClearHist, setConfirmClearHist] = useState(false);

  const activeTab = useMemo(
    () => tabs.find((t) => t.id === activeTabId) || tabs[0],
    [tabs, activeTabId]
  );

  const updateTab = useCallback((tabId, patch) => {
    setTabs((prev) => prev.map((t) => (t.id === tabId ? { ...t, ...patch } : t)));
  }, []);

  const refreshMetadata = useCallback(async (connId, schemaOverride = null) => {
    const schemaList = await fetchDatabaseSchemas(connId);
    setSchemas(schemaList);
    const chosen =
      schemaOverride ||
      schemaList.find((s) => s.is_default)?.name ||
      schemaList[0]?.name ||
      '';
    setActiveSchema(chosen);
    if (chosen) {
      const tblList = await fetchDatabaseTables(connId, { schema_name: chosen });
      setTables(tblList);
    } else {
      setTables([]);
    }
  }, []);

  const refreshSavedAndHistory = useCallback(async (connId) => {
    const [sq, hist] = await Promise.all([
      fetchSavedQueries(),
      fetchDatabaseHistory(connId, { limit: 100 }),
    ]);
    setSavedQueries(sq);
    setHistoryEntries(hist);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchDatabaseConnections(),
      fetchDatabaseConnection(numericConnId),
      fetchSavedQueries(),
      fetchDatabaseHistory(numericConnId, { limit: 100 }),
    ])
      .then(async ([conns, conn, sq, hist]) => {
        if (!active) return;
        setAllConnections(conns);
        setConnection(conn);
        setSavedQueries(sq);
        setHistoryEntries(hist);
        setSelectedTable(null);
        setTableDetail(null);

        try {
          const connected = await connectDatabase(numericConnId);
          if (!active) return;
          setConnection(connected);
          const schemaList = await fetchDatabaseSchemas(numericConnId);
          if (!active) return;
          setSchemas(schemaList);
          const defaultSchema =
            schemaList.find((s) => s.is_default)?.name || schemaList[0]?.name || '';
          setActiveSchema(defaultSchema);
          if (defaultSchema) {
            const tblList = await fetchDatabaseTables(numericConnId, {
              schema_name: defaultSchema,
            });
            if (active) setTables(tblList);
          }
          setWorkspaceError(null);
        } catch (err) {
          if (active) {
            setWorkspaceError(
              err instanceof Error ? err.message : 'Unable to connect to database.'
            );
          }
        } finally {
          if (active) setExplorerLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setWorkspaceError(err instanceof Error ? err.message : 'Unable to load workspace.');
          setExplorerLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [numericConnId]);

  const handleSelectSchema = async (schemaName) => {
    setActiveSchema(schemaName);
    try {
      const list = await fetchDatabaseTables(numericConnId, {
        schema_name: schemaName,
        search: tableSearch.trim() || undefined,
      });
      setTables(list);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : 'Unable to list tables.');
    }
  };

  const handleTableSearch = async (val) => {
    setTableSearch(val);
    if (!activeSchema) return;
    try {
      const list = await fetchDatabaseTables(numericConnId, {
        schema_name: activeSchema,
        search: val.trim() || undefined,
      });
      setTables(list);
    } catch {
      // Ignore transient search failures.
    }
  };

  const handleSelectTable = async (tbl) => {
    setSelectedTable(tbl);
    setShowInfoPanel(true);
    setInspectLoading(true);
    try {
      const detail = await inspectDatabaseTable(numericConnId, tbl.name, tbl.schema);
      setTableDetail(detail);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : 'Unable to inspect table.');
    } finally {
      setInspectLoading(false);
    }
  };

  const runQuery = async (sqlText, pageNum = 1, pSize = pageSize, confirmed = false) => {
    if (!sqlText.trim()) return;
    const tabId = activeTab.id;
    setExecuting(true);
    setWorkspaceError(null);
    updateTab(tabId, { error: null });

    try {
      const res = await executeDatabaseQuery(numericConnId, {
        query_text: sqlText,
        page: pageNum,
        page_size: pSize,
        max_rows: maxRows,
        timeout_seconds: timeoutSec,
        confirm_destructive: confirmed,
      });
      updateTab(tabId, { result: res, error: null });
      await refreshSavedAndHistory(numericConnId);
      if (res.has_result_set === false) {
        await refreshMetadata(numericConnId, activeSchema).catch(() => { });
      }
    } catch (err) {
      if (err && err.requiresConfirmation) {
        setPendingConfirm({
          message: err.message,
          verb: err.primaryVerb,
          sql: sqlText,
          page: pageNum,
          size: pSize,
        });
      } else {
        updateTab(tabId, {
          error: err instanceof Error ? err.message : 'Query execution failed.',
        });
        await refreshSavedAndHistory(numericConnId).catch(() => { });
      }
    } finally {
      setExecuting(false);
    }
  };

  const handleCancelQuery = async () => {
    try {
      await cancelDatabaseQuery(numericConnId);
    } catch {
      // Ignore if query already finished.
    }
  };

  const handleFormatSql = async () => {
    if (!activeTab?.sql?.trim()) return;
    try {
      const res = await formatSqlQuery(activeTab.sql);
      updateTab(activeTab.id, { sql: res.formatted_sql });
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : 'Unable to format SQL.');
    }
  };

  const handleAddTab = () => {
    const id = `tab-${Date.now()}`;
    const idx = tabs.length + 1;
    setTabs((prev) => [
      ...prev,
      { id, title: `Query ${idx}`, sql: '', savedQueryId: null, result: null, error: null },
    ]);
    setActiveTabId(id);
    setMainView('editor');
  };

  const handleCloseTab = (tabId) => {
    if (tabs.length <= 1) {
      updateTab(tabId, {
        title: 'Query 1',
        sql: '',
        savedQueryId: null,
        result: null,
        error: null,
      });
      return;
    }
    const nextTabs = tabs.filter((t) => t.id !== tabId);
    setTabs(nextTabs);
    if (activeTabId === tabId) {
      setActiveTabId(nextTabs[0].id);
    }
  };

  const handleInsertSelect = (detail) => {
    const quoted =
      connection?.database_type === 'mysql' ? `\`${detail.name}\`` : `"${detail.name}"`;
    const sql = `SELECT *\nFROM ${quoted}\nLIMIT 100;`;
    updateTab(activeTab.id, { sql, title: detail.name });
    setMainView('editor');
  };

  const handleOpenSavedQuery = (sq) => {
    const existing = tabs.find((t) => t.savedQueryId === sq.id);
    if (existing) {
      setActiveTabId(existing.id);
      setMainView('editor');
      return;
    }
    updateTab(activeTab.id, {
      title: sq.name,
      sql: sq.query_text,
      savedQueryId: sq.id,
      error: null,
    });
    setMainView('editor');
  };

  const handleSaveQuerySubmit = async (payload) => {
    setSavingQuery(true);
    try {
      let saved;
      if (payload.id) {
        saved = await updateSavedQuery(payload.id, {
          name: payload.name,
          folder_name: payload.folder_name,
          description: payload.description,
          query_text: payload.query_text,
          connection_id: payload.connection_id,
        });
      } else {
        saved = await createSavedQuery(payload);
      }
      updateTab(activeTab.id, { title: saved.name, savedQueryId: saved.id });
      setSaveModalState(null);
      await refreshSavedAndHistory(numericConnId);
    } finally {
      setSavingQuery(false);
    }
  };

  const handleDeleteSavedQuery = async (id) => {
    try {
      await deleteSavedQuery(id);
      await refreshSavedAndHistory(numericConnId);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : 'Unable to delete saved query.');
    }
  };

  const handleToggleConnect = async () => {
    if (!connection) return;
    try {
      if (connection.status === 'connected') {
        const updated = await disconnectDatabase(connection.id);
        setConnection(updated);
      } else {
        const updated = await connectDatabase(connection.id);
        setConnection(updated);
        await refreshMetadata(connection.id);
      }
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : 'Connection toggle failed.');
    }
  };

  const groupedSavedQueries = useMemo(() => {
    const q = savedSearch.trim().toLowerCase();
    const groups = {};
    savedQueries
      .filter((sq) => {
        if (!q) return true;
        return `${sq.name} ${sq.folder_name} ${sq.query_text}`.toLowerCase().includes(q);
      })
      .forEach((sq) => {
        const folder = sq.folder_name || 'General';
        if (!groups[folder]) groups[folder] = [];
        groups[folder].push(sq);
      });
    return groups;
  }, [savedQueries, savedSearch]);

  const filteredHistory = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    if (!q) return historyEntries;
    return historyEntries.filter((h) =>
      `${h.query_text} ${h.error_summary || ''} ${h.execution_status}`
        .toLowerCase()
        .includes(q)
    );
  }, [historyEntries, historySearch]);

  return (
    <div className="ds-db-workspace">
      <header className="ds-db-workspace__topbar">
        <div className="ds-db-workspace__topbar-left">
          <Link to="/databases">
            <Button variant="secondary" size="sm">
              <ArrowLeft size={13} />
              <span>Connections</span>
            </Button>
          </Link>

          <select
            className="ds-input ds-db-workspace__conn-select"
            value={connectionId}
            onChange={(e) => navigate(`/databases/${e.target.value}`)}
            aria-label="Switch database connection"
          >
            {allConnections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.database_type})
              </option>
            ))}
          </select>

          {connection && (
            <>
              <span
                className={`ds-db-ws-status ${connection.status === 'connected' ? 'is-connected' : ''
                  }`}
              >
                <span className="ds-db-ws-status__dot" aria-hidden="true" />
                {connection.status}
              </span>
              {connection.is_read_only && (
                <span className="ds-db-ws-readonly">
                  <Lock size={10} aria-hidden="true" />
                  Read-Only
                </span>
              )}
              {connection.server_version && (
                <span className="mono ds-db-workspace__ver">
                  {connection.server_version}
                </span>
              )}
            </>
          )}
        </div>

        <div className="ds-db-workspace__topbar-right">
          {connection && (
            <Button variant="secondary" size="sm" onClick={handleToggleConnect}>
              {connection.status === 'connected' ? <Unplug size={13} /> : <Plug size={13} />}
              <span>{connection.status === 'connected' ? 'Disconnect' : 'Connect'}</span>
            </Button>
          )}
          <Button
            variant={showInfoPanel ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setShowInfoPanel((p) => !p)}
          >
            {showInfoPanel ? <PanelRightClose size={13} /> : <PanelRightOpen size={13} />}
            <span>{showInfoPanel ? 'Hide Structure' : 'Table Structure'}</span>
          </Button>
        </div>
      </header>

      {workspaceError && (
        <div className="ds-db-ws-banner" role="alert">
          <span className="ds-db-ws-banner__main">
            <AlertTriangle size={15} />
            <span>{workspaceError}</span>
          </span>
          <button
            type="button"
            className="ds-db-ws-banner__close"
            onClick={() => setWorkspaceError(null)}
            aria-label="Dismiss error"
          >
            <X size={14} />
          </button>
        </div>
      )}

      <div className={`ds-db-workspace__layout ${showInfoPanel ? 'with-inspector' : ''}`}>
        <aside className="ds-db-workspace__sidebar">
          <SchemaExplorerTree
            schemas={schemas}
            activeSchema={activeSchema}
            tables={tables}
            selectedTable={selectedTable}
            search={tableSearch}
            loading={explorerLoading}
            onSearchChange={handleTableSearch}
            onSelectSchema={handleSelectSchema}
            onSelectTable={handleSelectTable}
            onRefresh={() => refreshMetadata(numericConnId, activeSchema)}
          />

          <div className="ds-db-saved-panel">
            <div className="ds-db-saved-panel__head">
              <span className="ds-section-heading">Saved Queries</span>
              <Badge variant="muted">{savedQueries.length}</Badge>
            </div>
            <div className="ds-db-saved-search-wrap">
              <Search size={12} className="ds-db-saved-search-icon" aria-hidden="true" />
              <input
                type="text"
                className="ds-input ds-db-saved-search-input"
                value={savedSearch}
                onChange={(e) => setSavedSearch(e.target.value)}
                placeholder="Search saved queries..."
                aria-label="Search saved queries"
              />
              {savedSearch && (
                <button
                  type="button"
                  className="ds-db-saved-search-clear"
                  onClick={() => setSavedSearch('')}
                  aria-label="Clear saved query search"
                >
                  <X size={12} />
                </button>
              )}
            </div>

            <div className="ds-db-saved-panel__list">
              {Object.keys(groupedSavedQueries).length === 0 ? (
                <div className="ds-db-saved-empty">
                  {savedSearch ? 'No matching queries.' : 'No saved queries yet.'}
                </div>
              ) : (
                Object.entries(groupedSavedQueries).map(([folder, items]) => (
                  <div key={folder} className="ds-db-saved-folder">
                    <div className="ds-db-saved-folder__name">
                      <span className="ds-db-saved-folder__title">
                        <Folder size={11} aria-hidden="true" />
                        <span>{folder}</span>
                      </span>
                      <span className="mono">{items.length}</span>
                    </div>
                    {items.map((sq) => (
                      <div key={sq.id} className="ds-db-saved-row">
                        <button
                          type="button"
                          className="ds-db-saved-row__btn"
                          onClick={() => handleOpenSavedQuery(sq)}
                          title={sq.description || sq.name}
                        >
                          <Bookmark size={12} aria-hidden="true" />
                          <span>{sq.name}</span>
                        </button>
                        <button
                          type="button"
                          className="ds-db-saved-row__delete"
                          onClick={() => handleDeleteSavedQuery(sq.id)}
                          aria-label={`Delete saved query ${sq.name}`}
                          title="Delete saved query"
                        >
                          <Trash2 size={11} />
                        </button>
                      </div>
                    ))}
                  </div>
                ))
              )}
            </div>
          </div>
        </aside>

        <main className="ds-db-workspace__main">
          <div className="ds-db-workspace__subtabs" role="tablist" aria-label="Workspace view">
            <button
              type="button"
              role="tab"
              aria-selected={mainView === 'editor'}
              className={`ds-db-subtab ${mainView === 'editor' ? 'is-active' : ''}`}
              onClick={() => setMainView('editor')}
            >
              <Terminal size={13} aria-hidden="true" />
              <span>SQL Query Editor</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mainView === 'history'}
              className={`ds-db-subtab ${mainView === 'history' ? 'is-active' : ''}`}
              onClick={() => setMainView('history')}
            >
              <Clock size={13} aria-hidden="true" />
              <span>History</span>
              <span className="ds-db-subtab__count">{historyEntries.length}</span>
            </button>
          </div>

          {mainView === 'editor' ? (
            <div className="ds-db-editor-pane">
              <div className="ds-db-tabs-strip">
                {tabs.map((tab) => (
                  <div
                    key={tab.id}
                    className={`ds-db-query-tab ${tab.id === activeTab.id ? 'is-active' : ''}`}
                  >
                    <button
                      type="button"
                      className="ds-db-query-tab__label"
                      onClick={() => setActiveTabId(tab.id)}
                      title={tab.title}
                    >
                      {tab.title}
                    </button>
                    <button
                      type="button"
                      className="ds-db-query-tab__close"
                      onClick={() => handleCloseTab(tab.id)}
                      aria-label={`Close ${tab.title}`}
                    >
                      <X size={11} />
                    </button>
                  </div>
                ))}
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleAddTab}
                  aria-label="New query tab"
                  title="New query tab"
                >
                  <Plus size={13} />
                </Button>
              </div>

              <div className="ds-db-editor-controls">
                <div className="ds-db-editor-actions">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => runQuery(activeTab.sql, 1, pageSize, false)}
                    disabled={executing || !activeTab.sql.trim()}
                  >
                    <Play size={13} />
                    <span>{executing ? 'Running...' : 'Execute'}</span>
                  </Button>
                  {executing && (
                    <Button variant="secondary" size="sm" onClick={handleCancelQuery}>
                      <Square size={12} />
                      <span>Cancel</span>
                    </Button>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleFormatSql}
                    disabled={executing || !activeTab.sql.trim()}
                  >
                    <Sparkles size={13} />
                    <span>Format SQL</span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      updateTab(activeTab.id, { sql: '', result: null, error: null })
                    }
                  >
                    <Eraser size={13} />
                    <span>Clear</span>
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={!activeTab.sql.trim()}
                    onClick={() => {
                      const existing = activeTab.savedQueryId
                        ? savedQueries.find((s) => s.id === activeTab.savedQueryId) || null
                        : null;
                      setSaveModalState({ initial: existing });
                    }}
                  >
                    <Save size={13} />
                    <span>{activeTab.savedQueryId ? 'Update Saved' : 'Save Query'}</span>
                  </Button>
                </div>

                <div className="ds-db-editor-limits">
                  <label className="ds-db-inline-opt">
                    <span>Timeout (s)</span>
                    <input
                      type="number"
                      min={1}
                      max={120}
                      className="ds-input mono"
                      value={timeoutSec}
                      onChange={(e) => setTimeoutSec(Number(e.target.value) || 15)}
                      aria-label="Query timeout seconds"
                    />
                  </label>
                  <label className="ds-db-inline-opt">
                    <span>Max rows</span>
                    <select
                      className="ds-input mono"
                      value={maxRows}
                      onChange={(e) => setMaxRows(Number(e.target.value))}
                      aria-label="Maximum fetched rows"
                    >
                      {[250, 1000, 2500, 5000].map((v) => (
                        <option key={v} value={v}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              </div>

              <SqlEditor
                value={activeTab.sql}
                onChange={(nextSql) => updateTab(activeTab.id, { sql: nextSql })}
                onExecute={() => runQuery(activeTab.sql, 1, pageSize, false)}
              />

              <QueryResultsViewer
                result={activeTab.result}
                loading={executing}
                error={activeTab.error}
                pageSize={pageSize}
                onPageChange={(nextPage) => runQuery(activeTab.sql, nextPage, pageSize, false)}
                onPageSizeChange={(nextSize) => {
                  setPageSize(nextSize);
                  if (activeTab.sql.trim()) {
                    runQuery(activeTab.sql, 1, nextSize, false);
                  }
                }}
              />
            </div>
          ) : (
            <div className="ds-db-history-pane">
              <div className="ds-db-history-pane__bar">
                <div className="ds-db-saved-search-wrap ds-db-history-search">
                  <Search size={13} className="ds-db-saved-search-icon" aria-hidden="true" />
                  <input
                    type="text"
                    className="ds-input ds-db-saved-search-input"
                    value={historySearch}
                    onChange={(e) => setHistorySearch(e.target.value)}
                    placeholder="Search SQL history..."
                    aria-label="Search SQL query history"
                  />
                  {historySearch && (
                    <button
                      type="button"
                      className="ds-db-saved-search-clear"
                      onClick={() => setHistorySearch('')}
                      aria-label="Clear history search"
                    >
                      <X size={12} />
                    </button>
                  )}
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  className="ds-db-ws-delete-btn"
                  disabled={historyEntries.length === 0}
                  onClick={() => setConfirmClearHist(true)}
                >
                  <Trash2 size={13} />
                  <span>Clear History</span>
                </Button>
              </div>

              {filteredHistory.length === 0 ? (
                <div className="ds-db-ws-empty">
                  <Clock size={18} aria-hidden="true" />
                  <span>
                    {historySearch
                      ? 'No history entries match your search.'
                      : 'No query execution history for this connection yet.'}
                  </span>
                </div>
              ) : (
                <div className="ds-db-history-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Status</th>
                        <th>SQL Query</th>
                        <th>Rows</th>
                        <th>Duration</th>
                        <th>Executed</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredHistory.map((row) => (
                        <tr key={row.id} className="ds-db-history-row">
                          <td>
                            <span
                              className={`ds-db-history-status ${row.execution_status === 'success' ? 'is-success' : ''
                                }`}
                            >
                              <span
                                className="ds-db-history-status__dot"
                                aria-hidden="true"
                              />
                              {row.execution_status}
                            </span>
                          </td>
                          <td className="mono ds-db-history-sql">
                            <div>{row.query_text}</div>
                            {row.error_summary && (
                              <div className="ds-db-history-err">{row.error_summary}</div>
                            )}
                          </td>
                          <td className="mono">{row.returned_row_count}</td>
                          <td
                            className={`mono ${getDurationClass(row.execution_duration)}`}
                          >
                            {row.execution_duration} ms
                          </td>
                          <td className="mono ds-db-history-date">
                            {new Date(row.executed_at).toLocaleString()}
                          </td>
                          <td>
                            <div className="ds-db-ws-actions">
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => {
                                  updateTab(activeTab.id, {
                                    sql: row.query_text,
                                    error: null,
                                  });
                                  setMainView('editor');
                                }}
                              >
                                <Play size={12} />
                                <span>Load</span>
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                className="ds-db-ws-delete-btn"
                                onClick={async () => {
                                  await deleteDatabaseHistoryEntry(row.id);
                                  await refreshSavedAndHistory(numericConnId);
                                }}
                                aria-label={`Delete history ${row.id}`}
                                title="Delete entry"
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
            </div>
          )}
        </main>

        {showInfoPanel && (
          <aside className="ds-db-workspace__inspector">
            <TableInspectorPanel
              tableDetail={tableDetail}
              loading={inspectLoading}
              onInsertSelect={handleInsertSelect}
            />
          </aside>
        )}
      </div>

      <Modal
        open={Boolean(saveModalState)}
        title={saveModalState?.initial ? 'Update Saved Query' : 'Save SQL Query'}
        subtitle="Saved queries persist locally and never auto-execute when opened."
        onClose={() => setSaveModalState(null)}
        maxWidth={500}
      >
        {saveModalState && (
          <SaveQueryForm
            initial={saveModalState.initial}
            activeSql={activeTab?.sql || ''}
            connectionId={numericConnId}
            onSave={handleSaveQuerySubmit}
            onCancel={() => setSaveModalState(null)}
            saving={savingQuery}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(pendingConfirm)}
        title={`Confirm ${pendingConfirm?.verb || 'Destructive'} SQL Statement`}
        message={
          pendingConfirm?.message ||
          'This SQL statement may permanently alter schema or modify/delete rows.'
        }
        detail={pendingConfirm?.sql}
        confirmLabel="Execute Statement"
        busy={executing}
        onConfirm={() => {
          const req = pendingConfirm;
          setPendingConfirm(null);
          if (req) runQuery(req.sql, req.page, req.size, true);
        }}
        onCancel={() => setPendingConfirm(null)}
      />

      <ConfirmDialog
        open={confirmClearHist}
        title="Clear Connection Query History"
        message="Delete all recorded SQL execution history entries for this connection?"
        confirmLabel="Clear History"
        onConfirm={async () => {
          await clearDatabaseHistory(numericConnId);
          setConfirmClearHist(false);
          await refreshSavedAndHistory(numericConnId);
        }}
        onCancel={() => setConfirmClearHist(false)}
      />
    </div>
  );
}
