import { Plus, ShieldAlert, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  createAIMemory,
  deleteAIMemory,
  fetchAIMemories,
  fetchAIToolExecutions,
  fetchAIToolPermissions,
  normalizeApiError,
  updateAIMemory,
  updateAIToolPermission,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function PermissionsMemoryPage() {
  const [permissions, setPermissions] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [memories, setMemories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [memForm, setMemForm] = useState({
    memory_type: 'preference',
    title: '',
    content: '',
  });

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAIToolPermissions(),
      fetchAIToolExecutions(50),
      fetchAIMemories(),
    ])
      .then(([p, ex, mem]) => {
        if (!active) return;
        setPermissions(p || []);
        setExecutions(ex || []);
        setMemories(mem || []);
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

  async function handleAddMemory(e) {
    e.preventDefault();
    setError(null);
    try {
      const created = await createAIMemory({
        memory_type: memForm.memory_type,
        title: memForm.title.trim(),
        content: memForm.content.trim(),
        enabled: true,
        user_approved: true,
      });
      setMemories((prev) => [created, ...prev]);
      setMemForm({ memory_type: 'preference', title: '', content: '' });
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">AI Security Permissions, Memory &amp; Audit Log</h1>
          <p className="ds-page-subtitle">
            Control per-tool risk permissions (Level 3 destructive actions never skip confirmation), inspect execution logs, and manage explicit AI memory.
          </p>
        </div>
      </div>

      <AssistantNav />

      {error && <div className="ds-banner ds-banner--error" role="alert">{error}</div>}

      {loading ? (
        <LoadingSkeleton variant="table" count={4} label="Loading security matrix and memory records..." />
      ) : (
        <>
          <Card title="User-Controlled AI Memory" subtitle="Secrets, passwords, API keys, and tokens are blocked automatically from AI memory.">
            <form className="ds-form-grid" onSubmit={handleAddMemory}>
              <label className="ds-field">
                <span>Scope</span>
                <select className="ds-input" value={memForm.memory_type} onChange={(e) => setMemForm((p) => ({ ...p, memory_type: e.target.value }))}>
                  <option value="preference">User Preference</option>
                  <option value="project">Project Convention</option>
                  <option value="long_term">Long-Term Note</option>
                </select>
              </label>
              <label className="ds-field">
                <span>Title</span>
                <input className="ds-input" value={memForm.title} onChange={(e) => setMemForm((p) => ({ ...p, title: e.target.value }))} placeholder="e.g. FastAPI Service Layer Rule" required />
              </label>
              <label className="ds-field">
                <span>Memory Content</span>
                <input className="ds-input" value={memForm.content} onChange={(e) => setMemForm((p) => ({ ...p, content: e.target.value }))} placeholder="Keep business logic inside services/, never route handlers." required />
              </label>
              <div style={{ alignSelf: 'end' }}>
                <Button type="submit" variant="primary" size="sm"><Plus size={13} /> Save Memory</Button>
              </div>
            </form>

            {memories.length === 0 ? (
              <p className="ds-muted-text" style={{ marginTop: 10 }}>No saved AI memory entries.</p>
            ) : (
              <div className="ds-table-wrap" style={{ marginTop: 12 }}>
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Title</th>
                      <th>Content</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {memories.map((m) => (
                      <tr key={m.id}>
                        <td><Badge variant="neutral">{m.memory_type}</Badge></td>
                        <td>{m.title}</td>
                        <td>{m.content}</td>
                        <td><Badge variant={m.enabled ? 'success' : 'neutral'}>{m.enabled ? 'Active' : 'Disabled'}</Badge></td>
                        <td style={{ display: 'flex', gap: 6 }}>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={async () => {
                              const upd = await updateAIMemory(m.id, { enabled: !m.enabled });
                              setMemories((prev) => prev.map((x) => (x.id === upd.id ? upd : x)));
                            }}
                          >
                            {m.enabled ? 'Disable' : 'Enable'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={async () => {
                              await deleteAIMemory(m.id);
                              setMemories((prev) => prev.filter((x) => x.id !== m.id));
                            }}
                          >
                            <Trash2 size={12} />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card title="Tool Permission Matrix (Risk Levels 0–3)">
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Tool ID</th>
                    <th>Risk Level</th>
                    <th>Enabled</th>
                    <th>Trusted Low-Risk Opt-In</th>
                  </tr>
                </thead>
                <tbody>
                  {permissions.map((perm) => (
                    <tr key={perm.tool_id}>
                      <td className="mono">{perm.tool_id}</td>
                      <td>
                        <Badge variant={perm.risk_level >= 3 ? 'error' : perm.risk_level === 2 ? 'warning' : 'success'}>
                          Level {perm.risk_level}
                        </Badge>
                      </td>
                      <td>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={async () => {
                            try {
                              const upd = await updateAIToolPermission(perm.tool_id, { enabled: !perm.enabled });
                              setPermissions((prev) => prev.map((x) => (x.tool_id === upd.tool_id ? upd : x)));
                            } catch (err) {
                              setError(normalizeApiError(err));
                            }
                          }}
                        >
                          {perm.enabled ? 'Enabled' : 'Disabled'}
                        </Button>
                      </td>
                      <td>
                        {perm.risk_level >= 3 ? (
                          <span className="ds-muted-text"><ShieldAlert size={12} /> Always Requires Confirmation</span>
                        ) : perm.risk_level === 2 ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={async () => {
                              try {
                                const upd = await updateAIToolPermission(perm.tool_id, { trusted_auto_approve: !perm.trusted_auto_approve });
                                setPermissions((prev) => prev.map((x) => (x.tool_id === upd.tool_id ? upd : x)));
                              } catch (err) {
                                setError(normalizeApiError(err));
                              }
                            }}
                          >
                            {perm.trusted_auto_approve ? 'Trusted (Auto)' : 'Prompt Required'}
                          </Button>
                        ) : (
                          <span className="ds-muted-text">Safe Read / Low-Risk</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Immutable Tool Execution Audit Log">
            {executions.length === 0 ? (
              <p className="ds-muted-text">No tool invocations recorded yet.</p>
            ) : (
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Tool</th>
                      <th>Risk</th>
                      <th>Status</th>
                      <th>Latency</th>
                      <th>Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {executions.map((ex) => (
                      <tr key={ex.id}>
                        <td className="mono">{ex.tool_id}</td>
                        <td>L{ex.risk_level}</td>
                        <td><Badge variant={ex.status === 'executed' ? 'success' : ex.status === 'failed' ? 'error' : 'warning'}>{ex.status}</Badge></td>
                        <td className="mono">{ex.duration_ms != null ? `${ex.duration_ms}ms` : 'N/A'}</td>
                        <td className="mono">{new Date(ex.executed_at).toLocaleString()}</td>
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
