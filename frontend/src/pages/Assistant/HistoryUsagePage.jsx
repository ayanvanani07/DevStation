import {
  Activity,
  AlertTriangle,
  BarChart3,
  Coins,
  Cpu,
  Download,
  MessageSquare,
  Pin,
  Trash2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  deleteAIConversation,
  fetchAIConversations,
  fetchAIUsage,
  fetchAIUsageHistory,
  getUsageExportUrl,
  normalizeApiError,
  pruneAIUsage,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

function getLatencyClass(ms) {
  if (ms == null) return '';
  if (ms < 1000) return 'ds-ai-latency-fast';
  if (ms <= 3000) return 'ds-ai-latency-med';
  return 'ds-ai-latency-slow';
}

export function HistoryUsagePage() {
  const [usage, setUsage] = useState(null);
  const [history, setHistory] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [historyLimit, setHistoryLimit] = useState(100);
  const [searchTerm, setSearchTerm] = useState('');
  const [convSearch, setConvSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [pruneDialog, setPruneDialog] = useState(false);
  const [busyAction, setBusyAction] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  async function refreshHistory(limit = historyLimit) {
    const [u, h, c] = await Promise.all([
      fetchAIUsage(),
      fetchAIUsageHistory(limit),
      fetchAIConversations(),
    ]);
    setUsage(u);
    setHistory(h || []);
    setConversations(c || []);
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAIUsage(),
      fetchAIUsageHistory(historyLimit),
      fetchAIConversations(),
    ])
      .then(([u, h, c]) => {
        if (!active) return;
        setUsage(u);
        setHistory(h || []);
        setConversations(c || []);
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
  }, [historyLimit]);

  const filteredConversations = useMemo(() => {
    const q = convSearch.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => c.title.toLowerCase().includes(q));
  }, [conversations, convSearch]);

  const filteredHistory = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return history.filter((item) => {
      if (statusFilter === 'success' && !item.success) return false;
      if (statusFilter === 'failed' && item.success) return false;
      if (!q) return true;
      return (
        String(item.provider_name || '').toLowerCase().includes(q) ||
        String(item.model_name || '').toLowerCase().includes(q)
      );
    });
  }, [history, searchTerm, statusFilter]);

  const pageSize = 25;
  const totalPages = Math.max(1, Math.ceil(filteredHistory.length / pageSize));
  const pagedHistory = filteredHistory.slice((page - 1) * pageSize, page * pageSize);

  const byModel = useMemo(() => usage?.by_model || [], [usage]);
  const maxModelTokens = useMemo(
    () => Math.max(1, ...byModel.map((m) => Number(m.tokens || 0))),
    [byModel]
  );

  const byDay = useMemo(() => usage?.by_day || [], [usage]);
  const maxDayTokens = useMemo(
    () => Math.max(1, ...byDay.map((d) => Number(d.tokens || 0))),
    [byDay]
  );

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI History &amp; Usage</h1>
          <p className="ds-page-subtitle">
            Review past conversations, daily token trends, per-model costs, and retention cleanup.
          </p>
        </div>
        <div className="ds-ai-header-actions">
          <a
            href={getUsageExportUrl('csv')}
            target="_blank"
            rel="noreferrer"
            className="ds-btn ds-btn--secondary ds-btn--sm"
          >
            <Download size={13} />
            <span>Export CSV</span>
          </a>
          <a
            href={getUsageExportUrl('json')}
            target="_blank"
            rel="noreferrer"
            className="ds-btn ds-btn--secondary ds-btn--sm"
          >
            <Download size={13} />
            <span>Export JSON</span>
          </a>
          <Button variant="secondary" size="sm" onClick={() => setPruneDialog(true)}>
            <Trash2 size={13} />
            <span>Prune Old History</span>
          </Button>
        </div>
      </div>

      <AssistantNav />

      {error && (
        <div className="ds-ai-banner is-error" role="alert">
          <span className="ds-ai-banner__main">
            <AlertTriangle size={15} />
            <span>{error}</span>
          </span>
        </div>
      )}

      {notice && (
        <div className="ds-ai-banner is-info" role="status">
          <span className="ds-ai-banner__main">
            <span>{notice}</span>
          </span>
        </div>
      )}

      {usage?.limit_warning && (
        <div className="ds-ai-banner is-warn" role="status">
          <span className="ds-ai-banner__main">
            <AlertTriangle size={15} />
            <span>{usage.limit_warning}</span>
          </span>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton variant="table" count={4} label="Loading AI usage metrics..." />
      ) : (
        <>
          <div className="ds-ai-stats">
            <div className="ds-ai-stat is-info">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Total Requests</span>
                <Activity size={15} className="ds-ai-stat__icon" aria-hidden="true" />
              </div>
              <div className="ds-ai-stat__value">{usage?.total_requests ?? 0}</div>
              <div className="ds-ai-stat__sub">
                {usage?.local_requests ?? 0} local · {usage?.hosted_requests ?? 0} external
              </div>
            </div>

            <div className="ds-ai-stat">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Total Tokens</span>
                <Cpu size={15} className="ds-ai-stat__icon" aria-hidden="true" />
              </div>
              <div className="ds-ai-stat__value">{usage?.total_tokens ?? 0}</div>
              <div className="ds-ai-stat__sub">
                {usage?.total_input_tokens ?? 0} in / {usage?.total_output_tokens ?? 0} out
              </div>
            </div>

            <div className="ds-ai-stat">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Estimated Cost (USD)</span>
                <Coins size={15} className="ds-ai-stat__icon" aria-hidden="true" />
              </div>
              <div className="ds-ai-stat__value">
                {usage?.estimated_cost_usd != null ? `$${usage.estimated_cost_usd}` : 'N/A'}
              </div>
              <div className="ds-ai-stat__sub">Local engines cost $0.00</div>
            </div>

            <div className="ds-ai-stat is-ok">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Conversations</span>
                <MessageSquare size={15} className="ds-ai-stat__icon" aria-hidden="true" />
              </div>
              <div className="ds-ai-stat__value">{conversations.length}</div>
              <div className="ds-ai-stat__sub">Saved locally</div>
            </div>
          </div>

          {(byModel.length > 0 || byDay.length > 0) && (
            <div className="ds-ai-form-grid-2">
              {byModel.length > 0 && (
                <Card title="Tokens by Model" action={<BarChart3 size={14} />}>
                  <div className="ds-ai-bar-chart">
                    {byModel.slice(0, 6).map((m) => (
                      <div key={m.model_name} className="ds-ai-bar-row">
                        <span className="mono">{m.model_name}</span>
                        <div className="ds-ai-bar-track">
                          <div
                            className="ds-ai-bar-fill"
                            style={{
                              width: `${Math.max(4, Math.round((Number(m.tokens || 0) / maxModelTokens) * 100))}%`,
                            }}
                          />
                        </div>
                        <span className="mono ds-muted-text">{m.tokens} tok</span>
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              {byDay.length > 0 && (
                <Card title="Daily Token Trend (14 Days)" action={<BarChart3 size={14} />}>
                  <div className="ds-ai-bar-chart">
                    {byDay.slice(-7).map((d) => (
                      <div key={d.date} className="ds-ai-bar-row">
                        <span className="mono">{d.date}</span>
                        <div className="ds-ai-bar-track">
                          <div
                            className="ds-ai-bar-fill"
                            style={{
                              width: `${Math.max(4, Math.round((Number(d.tokens || 0) / maxDayTokens) * 100))}%`,
                            }}
                          />
                        </div>
                        <span className="mono ds-muted-text">{d.tokens} tok</span>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
          )}

          <Card
            title="Recent Conversations"
            action={
              <input
                className="ds-input"
                value={convSearch}
                onChange={(e) => setConvSearch(e.target.value)}
                placeholder="Filter conversations..."
                aria-label="Filter conversations"
              />
            }
          >
            {filteredConversations.length === 0 ? (
              <div className="ds-ai-empty">
                <p>No conversations stored yet.</p>
              </div>
            ) : (
              <div className="ds-ai-table-scroll">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Mode</th>
                      <th>Model</th>
                      <th>Messages</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredConversations.map((c) => (
                      <tr key={c.id} className="ds-ai-table-row">
                        <td>
                          <Link to={`/assistant/chat/${c.id}`} className="ds-table__link">
                            {c.pinned && <Pin size={11} aria-hidden="true" />} {c.title}
                          </Link>
                        </td>
                        <td>
                          <Badge variant="neutral">{c.mode}</Badge>
                        </td>
                        <td className="mono">{c.model_name || '—'}</td>
                        <td className="mono">{c.message_count}</td>
                        <td>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ds-ai-icon-btn is-danger"
                            aria-label={`Delete conversation ${c.title}`}
                            onClick={() => setDeleteTarget(c)}
                          >
                            <Trash2 size={13} />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card
            title="Usage History"
            action={
              <div className="ds-ai-btn-row">
                <input
                  className="ds-input"
                  value={searchTerm}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Filter provider or model..."
                  aria-label="Filter usage history"
                />
                <select
                  className="ds-input"
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  aria-label="Filter status"
                >
                  <option value="all">All Statuses</option>
                  <option value="success">Success</option>
                  <option value="failed">Failed</option>
                </select>
                <select
                  className="ds-input"
                  value={historyLimit}
                  onChange={(e) => {
                    setHistoryLimit(Number(e.target.value));
                    setPage(1);
                  }}
                  aria-label="History record limit"
                >
                  <option value={100}>Last 100</option>
                  <option value={250}>Last 250</option>
                  <option value={500}>Last 500</option>
                </select>
              </div>
            }
          >
            {filteredHistory.length === 0 ? (
              <div className="ds-ai-empty">
                <p>No AI requests match the selected filter.</p>
              </div>
            ) : (
              <>
                <div className="ds-ai-table-scroll">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Provider</th>
                        <th>Model</th>
                        <th>Input / Output Tokens</th>
                        <th>Latency</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pagedHistory.map((r) => (
                        <tr key={r.id} className="ds-ai-table-row">
                          <td>{r.provider_name}</td>
                          <td className="mono">{r.model_name || '—'}</td>
                          <td className="mono">
                            {r.input_tokens} / {r.output_tokens}{' '}
                            <span className="ds-ai-chip">
                              {r.tokens_estimated ? 'est' : 'reported'}
                            </span>
                          </td>
                          <td className={`mono ${getLatencyClass(r.latency_ms)}`}>
                            {r.latency_ms != null ? `${r.latency_ms} ms` : '—'}
                          </td>
                          <td>
                            <Badge variant={r.success ? 'success' : 'error'}>
                              {r.success ? 'Success' : 'Failed'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {totalPages > 1 && (
                  <div className="ds-ai-save-bar ds-ai-table-gap">
                    <span className="ds-muted-text">
                      Page {page} of {totalPages} ({filteredHistory.length} entries)
                    </span>
                    <div className="ds-ai-btn-row">
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={page >= totalPages}
                        onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </>
            )}
          </Card>
        </>
      )}

      <ConfirmDialog
        open={pruneDialog}
        title="Prune Retention History?"
        message="Remove unpinned conversations and usage logs older than the configured retention period?"
        confirmLabel="Prune Old Logs"
        busy={busyAction}
        onCancel={() => setPruneDialog(false)}
        onConfirm={async () => {
          setError(null);
          setBusyAction(true);
          try {
            const res = await pruneAIUsage(false);
            setPruneDialog(false);
            setNotice(
              `Pruned ${res.usage_deleted} usage record(s) and ${res.conversations_deleted} old unpinned chat(s).`
            );
            await refreshHistory();
          } catch (err) {
            setError(normalizeApiError(err));
          } finally {
            setBusyAction(false);
          }
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Conversation?"
        message={`Delete conversation "${deleteTarget?.title || ''}" and remove its recorded usage?`}
        confirmLabel="Delete"
        busy={busyAction}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          setError(null);
          setBusyAction(true);
          try {
            await deleteAIConversation(deleteTarget.id);
            setDeleteTarget(null);
            await refreshHistory();
          } catch (err) {
            setError(normalizeApiError(err));
          } finally {
            setBusyAction(false);
          }
        }}
      />
    </div>
  );
}
