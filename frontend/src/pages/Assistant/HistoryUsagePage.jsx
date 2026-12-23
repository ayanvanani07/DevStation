import {
  Activity,
  AlertTriangle,
  Coins,
  Cpu,
  MessageSquare,
  Trash2,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  deleteAIConversation,
  fetchAIConversations,
  fetchAIUsage,
  fetchAIUsageHistory,
  normalizeApiError,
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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAIUsage(),
      fetchAIUsageHistory(100),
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
  }, []);

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI History &amp; Usage</h1>
          <p className="ds-page-subtitle">
            Review past conversations, provider-reported vs estimated token counts, latency, and
            configurable token thresholds.
          </p>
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
                <span className="ds-ai-stat__icon" aria-hidden="true">
                  <Activity size={15} />
                </span>
              </div>
              <div className="ds-ai-stat__value">{usage?.total_requests ?? 0}</div>
              <div className="ds-ai-stat__sub">Recorded completions</div>
            </div>

            <div className="ds-ai-stat">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Total Tokens</span>
                <span className="ds-ai-stat__icon" aria-hidden="true">
                  <Cpu size={15} />
                </span>
              </div>
              <div className="ds-ai-stat__value">{usage?.total_tokens ?? 0}</div>
              <div className="ds-ai-stat__sub">Input &amp; output combined</div>
            </div>

            <div className="ds-ai-stat">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Estimated Cost (USD)</span>
                <span className="ds-ai-stat__icon" aria-hidden="true">
                  <Coins size={15} />
                </span>
              </div>
              <div className="ds-ai-stat__value">
                {usage?.estimated_cost_usd != null ? `$${usage.estimated_cost_usd}` : 'N/A'}
              </div>
              <div className="ds-ai-stat__sub">Local engines cost $0.00</div>
            </div>

            <div className="ds-ai-stat is-ok">
              <div className="ds-ai-stat__top">
                <span className="ds-ai-stat__label">Conversations</span>
                <span className="ds-ai-stat__icon" aria-hidden="true">
                  <MessageSquare size={15} />
                </span>
              </div>
              <div className="ds-ai-stat__value">{conversations.length}</div>
              <div className="ds-ai-stat__sub">Saved locally</div>
            </div>
          </div>

          <Card title="Recent Conversations">
            {conversations.length === 0 ? (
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
                    {conversations.map((c) => (
                      <tr key={c.id} className="ds-ai-table-row">
                        <td>
                          <Link to={`/assistant/chat/${c.id}`} className="ds-table__link">
                            {c.title}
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
                            onClick={async () => {
                              await deleteAIConversation(c.id);
                              setConversations((prev) =>
                                prev.filter((item) => item.id !== c.id)
                              );
                            }}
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

          <Card title="Usage History">
            {history.length === 0 ? (
              <div className="ds-ai-empty">
                <p>No AI requests recorded yet.</p>
              </div>
            ) : (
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
                    {history.map((r) => (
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
            )}
          </Card>
        </>
      )}
    </div>
  );
}
