import { Trash2 } from 'lucide-react';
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
            Review past conversations, provider-reported vs estimated token counts, latency, and configurable token thresholds.
          </p>
        </div>
      </div>

      <AssistantNav />

      {error && <div className="ds-banner ds-banner--error">{error}</div>}
      {usage?.limit_warning && <div className="ds-banner ds-banner--warn">{usage.limit_warning}</div>}

      {loading ? (
        <LoadingSkeleton variant="table" count={4} label="Loading AI usage metrics..." />
      ) : (
        <>
          <div className="ds-servers-summary">
            <Card>
              <div className="ds-stat-label">Total Requests</div>
              <div className="ds-stat-value">{usage?.total_requests ?? 0}</div>
            </Card>
            <Card>
              <div className="ds-stat-label">Total Tokens</div>
              <div className="ds-stat-value">{usage?.total_tokens ?? 0}</div>
            </Card>
            <Card>
              <div className="ds-stat-label">Estimated Cost (USD)</div>
              <div className="ds-stat-value">
                {usage?.estimated_cost_usd != null ? `$${usage.estimated_cost_usd}` : 'N/A'}
              </div>
            </Card>
            <Card>
              <div className="ds-stat-label">Conversations</div>
              <div className="ds-stat-value">{conversations.length}</div>
            </Card>
          </div>

          <Card title="Recent Conversations">
            {conversations.length === 0 ? (
              <p className="ds-muted-text">No conversations stored.</p>
            ) : (
              <div className="ds-table-wrap">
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
                      <tr key={c.id}>
                        <td>
                          <Link to={`/assistant/chat/${c.id}`} className="ds-table__link">{c.title}</Link>
                        </td>
                        <td><Badge variant="neutral">{c.mode}</Badge></td>
                        <td className="mono">{c.model_name || '—'}</td>
                        <td>{c.message_count}</td>
                        <td>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={async () => {
                              await deleteAIConversation(c.id);
                              setConversations((prev) => prev.filter((item) => item.id !== c.id));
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
              <p className="ds-muted-text">No AI requests recorded yet.</p>
            ) : (
              <div className="ds-table-wrap">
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
                      <tr key={r.id}>
                        <td>{r.provider_name}</td>
                        <td className="mono">{r.model_name || '—'}</td>
                        <td className="mono">
                          {r.input_tokens} / {r.output_tokens} {r.tokens_estimated ? '(est)' : '(reported)'}
                        </td>
                        <td className="mono">{r.latency_ms != null ? `${r.latency_ms} ms` : '—'}</td>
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
