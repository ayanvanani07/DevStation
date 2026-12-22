import { AlertTriangle, BookmarkPlus, Eye, Play, Search, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  clearApiHistory,
  deleteApiHistoryEntry,
  fetchApiHistory,
  fetchApiHistoryDetail,
  saveApiRequest,
} from '../../services/apiWorkbenchService';
import { ApiWorkbenchNav } from './ApiWorkbenchNav';
import './History.css';

const METHODS = ['', 'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'];

const STATUS_LABELS = {
  200: 'OK',
  201: 'Created',
  202: 'Accepted',
  204: 'No Content',
  301: 'Moved',
  302: 'Found',
  304: 'Not Modified',
  400: 'Bad Request',
  401: 'Unauthorized',
  403: 'Forbidden',
  404: 'Not Found',
  405: 'Method Not Allowed',
  408: 'Timeout',
  409: 'Conflict',
  422: 'Unprocessable',
  429: 'Too Many Req',
  500: 'Server Error',
  502: 'Bad Gateway',
  503: 'Unavailable',
  504: 'Gateway Timeout',
};

function getMethodClass(method) {
  const m = (method || '').toUpperCase();
  if (m === 'GET') return 'is-get';
  if (m === 'POST') return 'is-post';
  if (m === 'PUT') return 'is-put';
  if (m === 'PATCH') return 'is-patch';
  if (m === 'DELETE') return 'is-delete';
  return 'is-other';
}

function getStatusMeta(statusCode, executionStatus) {
  if (!statusCode) {
    return { cls: 'is-err', text: executionStatus || 'ERROR' };
  }
  const code = Number(statusCode);
  const label = STATUS_LABELS[code] ? ` ${STATUS_LABELS[code]}` : '';
  if (code >= 200 && code < 300) return { cls: 'is-2xx', text: `${code}${label}` };
  if (code >= 300 && code < 400) return { cls: 'is-3xx', text: `${code}${label}` };
  if (code >= 400 && code < 500) return { cls: 'is-4xx', text: `${code}${label}` };
  if (code >= 500) return { cls: 'is-5xx', text: `${code}${label}` };
  return { cls: 'is-1xx', text: `${code}${label}` };
}

function getTimingClass(ms) {
  if (ms === null || ms === undefined) return '';
  if (ms < 300) return 'is-fast';
  if (ms <= 1000) return 'is-med';
  return 'is-slow';
}

export function HistoryPage() {
  const navigate = useNavigate();

  const [entries, setEntries] = useState([]);
  const [search, setSearch] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [detail, setDetail] = useState(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);

  const loadHistory = useCallback(async (searchText, method) => {
    const params = {};
    if (searchText) params.search = searchText;
    if (method) params.method = method;
    const rows = await fetchApiHistory(params);
    setEntries(rows);
  }, []);

  useEffect(() => {
    let active = true;
    const params = {};
    if (search) params.search = search;
    if (methodFilter) params.method = methodFilter;
    fetchApiHistory(params)
      .then((rows) => {
        if (!active) return;
        setEntries(rows);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load request history.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search, methodFilter]);

  const handleInspect = async (historyId) => {
    try {
      const item = await fetchApiHistoryDetail(historyId);
      setDetail(item);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load history details.');
    }
  };

  const handleRerun = async (historyId) => {
    try {
      const item = await fetchApiHistoryDetail(historyId);
      const snap = item.redacted_request_snapshot || {};
      navigate('/api-workbench', {
        state: {
          rerunRequest: {
            name: item.request_name,
            method: item.method,
            url: item.redacted_url,
            collection_id: item.collection_id,
            configuration: snap.configuration || {},
          },
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to prepare re-run request.');
    }
  };

  const handleSaveAsRequest = async (historyId) => {
    try {
      const item = await fetchApiHistoryDetail(historyId);
      const snap = item.redacted_request_snapshot || {};
      const saved = await saveApiRequest({
        name: `${item.request_name} (from History)`,
        method: item.method,
        url: item.redacted_url,
        collection_id: item.collection_id,
        configuration: snap.configuration || {},
      });
      navigate(`/api-workbench/requests/${saved.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save history entry as request.');
    }
  };

  const handleDeleteEntry = async (id) => {
    try {
      await deleteApiHistoryEntry(id);
      await loadHistory(search, methodFilter);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete history entry.');
    }
  };

  const handleClearAll = async () => {
    setClearing(true);
    try {
      await clearApiHistory();
      setConfirmClear(false);
      await loadHistory(search, methodFilter);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to clear history.');
    } finally {
      setClearing(false);
    }
  };

  return (
    <div className="ds-api-history">
      <ApiWorkbenchNav
        rightSlot={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setConfirmClear(true)}
            disabled={entries.length === 0}
          >
            <Trash2 size={14} />
            <span>Clear History</span>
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
        title="Execution History"
        subtitle="Bounded to the latest 500 entries. Credentials, sensitive headers, and secret fields are redacted."
        actions={
          <div className="ds-api-history__filters">
            <select
              className="ds-input ds-api-history__method-filter"
              value={methodFilter}
              onChange={(e) => setMethodFilter(e.target.value)}
              aria-label="Filter by HTTP method"
            >
              {METHODS.map((m) => (
                <option key={m || 'all'} value={m}>
                  {m || 'All Methods'}
                </option>
              ))}
            </select>
            <div className="ds-api-history__search-wrap">
              <Search size={13} className="ds-api-history__search-icon" aria-hidden="true" />
              <input
                type="search"
                className="ds-input ds-api-history__search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search URL or name..."
                aria-label="Search history"
              />
            </div>
          </div>
        }
      >
        {loading ? (
          <div className="ds-empty-state">Loading execution history...</div>
        ) : entries.length === 0 ? (
          <div className="ds-empty-state">
            No API request history recorded yet. Execute a request from the Workbench.
          </div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Name / Redacted URL</th>
                  <th>Status</th>
                  <th>Timing</th>
                  <th>Executed</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((row) => {
                  const status = getStatusMeta(row.status_code, row.execution_status);
                  const timingCls = getTimingClass(row.duration_ms);
                  return (
                    <tr key={row.id} className="ds-api-history__row">
                      <td>
                        <span className={`ds-http-method mono ${getMethodClass(row.method)}`}>
                          {row.method}
                        </span>
                      </td>
                      <td>
                        <div className="ds-api-history__name">{row.request_name}</div>
                        <div className="ds-api-history__url mono" title={row.redacted_url}>
                          {row.redacted_url}
                        </div>
                      </td>
                      <td>
                        <span className={`ds-http-status mono ${status.cls}`}>
                          <span className="ds-http-status__dot" aria-hidden="true" />
                          {status.text}
                        </span>
                      </td>
                      <td className={`mono ds-api-history__time ${timingCls}`}>
                        {row.duration_ms !== null && row.duration_ms !== undefined
                          ? `${Math.round(row.duration_ms)} ms`
                          : '—'}
                      </td>
                      <td className="mono ds-api-history__date">
                        {new Date(row.executed_at).toLocaleString()}
                      </td>
                      <td>
                        <div className="ds-table__actions">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleInspect(row.id)}
                            title="Inspect snapshot"
                            aria-label={`Inspect ${row.request_name}`}
                          >
                            <Eye size={13} />
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleRerun(row.id)}
                            title="Re-run in Workbench"
                            aria-label={`Re-run ${row.request_name}`}
                          >
                            <Play size={13} />
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleSaveAsRequest(row.id)}
                            title="Save as request"
                            aria-label={`Save ${row.request_name} as request`}
                          >
                            <BookmarkPlus size={13} />
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleDeleteEntry(row.id)}
                            title="Delete entry"
                            aria-label={`Delete history ${row.id}`}
                          >
                            <Trash2 size={13} />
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
        open={Boolean(detail)}
        title={detail ? `History Snapshot: ${detail.request_name}` : 'History Snapshot'}
        subtitle="Sensitive credentials and secrets are masked before storage."
        onClose={() => setDetail(null)}
        maxWidth={680}
      >
        {detail && (
          <div className="ds-api-history-detail">
            <div className="ds-api-history-detail__meta mono">
              <span className={`ds-http-method ${getMethodClass(detail.method)}`}>
                {detail.method}
              </span>
              {detail.status_code && (
                <span
                  className={`ds-http-status ${
                    getStatusMeta(detail.status_code, detail.execution_status).cls
                  }`}
                >
                  <span className="ds-http-status__dot" aria-hidden="true" />
                  {getStatusMeta(detail.status_code, detail.execution_status).text}
                </span>
              )}
              <span>{detail.redacted_url}</span>
            </div>
            {detail.error_message && (
              <div className="ds-form__error">{detail.error_message}</div>
            )}
            <pre className="ds-api-history-detail__pre mono">
              {JSON.stringify(detail.redacted_request_snapshot, null, 2)}
            </pre>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={confirmClear}
        title="Clear API Execution History"
        message="Delete all recorded API Workbench execution history entries?"
        detail="Saved collections and requests will not be affected."
        confirmLabel="Clear History"
        busy={clearing}
        onConfirm={handleClearAll}
        onCancel={() => setConfirmClear(false)}
      />
    </div>
  );
}
