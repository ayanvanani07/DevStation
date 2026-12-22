import { Camera, Globe, Plug, Plus, Search, Shield, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import {
  deleteAIIntegration,
  deleteBrowserPermission,
  executeBrowserAction,
  fetchAIIntegrations,
  fetchAITools,
  fetchBrowserPermissions,
  fetchBrowserStatus,
  fetchBuiltinSoftwareConnectors,
  normalizeApiError,
  registerAIIntegration,
  testAIIntegration,
  toggleAIIntegration,
  upsertBrowserPermission,
} from '../../services/aiService';
import { AssistantNav } from './AssistantNav';
import './Assistant.css';

export function ToolsBrowserMCPPage() {
  const [tools, setTools] = useState([]);
  const [browserStatus, setBrowserStatus] = useState(null);
  const [browserPerms, setBrowserPerms] = useState([]);
  const [software, setSoftware] = useState([]);
  const [integrations, setIntegrations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const [domainInput, setDomainInput] = useState('localhost');
  const [allowInteract, setAllowInteract] = useState(false);
  const [targetUrl, setTargetUrl] = useState('http://127.0.0.1:5173');
  const [browserResult, setBrowserResult] = useState(null);
  const [browserBusy, setBrowserBusy] = useState(false);

  const [mcpForm, setMcpForm] = useState({
    name: '',
    connector_kind: 'mcp_http',
    endpoint_or_command: 'http://127.0.0.1:3333/mcp',
  });

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAITools(),
      fetchBrowserStatus(),
      fetchBrowserPermissions(),
      fetchBuiltinSoftwareConnectors(),
      fetchAIIntegrations(),
    ])
      .then(([t, bs, bp, sw, ints]) => {
        if (!active) return;
        setTools(t || []);
        setBrowserStatus(bs);
        setBrowserPerms(bp || []);
        setSoftware(sw || []);
        setIntegrations(ints || []);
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

  async function handleAddDomain(e) {
    e.preventDefault();
    setError(null);
    try {
      const saved = await upsertBrowserPermission({
        domain_pattern: domainInput.trim(),
        allow_read: true,
        allow_interact: allowInteract,
        allow_screenshots: true,
        enabled: true,
      });
      setBrowserPerms((prev) => {
        const filtered = prev.filter((p) => p.id !== saved.id);
        return [...filtered, saved];
      });
      setDomainInput('');
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  async function handleBrowserInspect(action) {
    setBrowserBusy(true);
    setError(null);
    try {
      const res = await executeBrowserAction({
        action,
        url: targetUrl.trim(),
        confirmed: false,
      });
      setBrowserResult(res);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setBrowserBusy(false);
    }
  }

  async function handleRegisterMCP(e) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await registerAIIntegration({
        integration_type: 'mcp',
        connector_kind: mcpForm.connector_kind,
        name: mcpForm.name.trim(),
        endpoint_or_command: mcpForm.endpoint_or_command.trim(),
        enabled: true,
      });
      setIntegrations((prev) => [...prev, created]);
      setMcpForm({ name: '', connector_kind: 'mcp_http', endpoint_or_command: 'http://127.0.0.1:3333/mcp' });
      setNotice(`Registered MCP server '${created.name}'. Click "Test & Discover" to inspect untrusted tools.`);
    } catch (err) {
      setError(normalizeApiError(err));
    }
  }

  return (
    <div className="ds-ai-page">
      <div className="ds-page-header">
        <div>
          <h1 className="ds-page-title">Universal Tools, Browser Control &amp; MCP</h1>
          <p className="ds-page-subtitle">
            Scoped Chrome/Edge website inspection, software connectors, MCP discovery, and registered DevStation tools.
          </p>
        </div>
      </div>

      <AssistantNav />

      {error && <div className="ds-banner ds-banner--error" role="alert">{error}</div>}
      {notice && <div className="ds-banner ds-banner--info" role="status">{notice}</div>}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading Universal AI tools, browser control, and MCP integrations..." />
      ) : (
        <>
          <Card
            title="Website &amp; Browser Control (CDP)"
            subtitle={`Detected browser binary: ${browserStatus?.executable || 'Not detected'} · Strictly restricted to allowlisted domains`}
          >
            <form className="ds-form-grid" onSubmit={handleAddDomain}>
              <label className="ds-field">
                <span>Authorize Host / Domain Pattern</span>
                <input
                  className="ds-input mono"
                  value={domainInput}
                  onChange={(e) => setDomainInput(e.target.value)}
                  placeholder="localhost, 127.0.0.1, *.myapp.test"
                  required
                />
              </label>
              <label className="ds-checkbox" style={{ alignSelf: 'end', paddingBottom: 8 }}>
                <input type="checkbox" checked={allowInteract} onChange={(e) => setAllowInteract(e.target.checked)} />
                <span>Allow click/fill (still blocks passwords/payments)</span>
              </label>
              <div style={{ alignSelf: 'end' }}>
                <Button type="submit" variant="primary" size="sm"><Shield size={13} /> Allow Domain</Button>
              </div>
            </form>

            {browserPerms.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
                {browserPerms.map((bp) => (
                  <Badge key={bp.id} variant="active">
                    <span className="mono">{bp.domain_pattern}</span>
                    <button
                      type="button"
                      className="ds-icon-btn"
                      onClick={async () => {
                        await deleteBrowserPermission(bp.id);
                        setBrowserPerms((prev) => prev.filter((x) => x.id !== bp.id));
                      }}
                      title="Revoke domain"
                    >
                      <Trash2 size={11} />
                    </button>
                  </Badge>
                ))}
              </div>
            )}

            <div className="ds-form-grid" style={{ marginTop: 12 }}>
              <label className="ds-field">
                <span>Authorized URL to Inspect</span>
                <input className="ds-input mono" value={targetUrl} onChange={(e) => setTargetUrl(e.target.value)} />
              </label>
              <div style={{ display: 'flex', gap: 8, alignItems: 'end' }}>
                <Button variant="secondary" size="sm" disabled={browserBusy} onClick={() => handleBrowserInspect('inspect')}>
                  <Search size={13} /> {browserBusy ? 'Inspecting...' : 'Inspect Page'}
                </Button>
                <Button variant="secondary" size="sm" disabled={browserBusy} onClick={() => handleBrowserInspect('screenshot')}>
                  <Camera size={13} /> Screenshot
                </Button>
              </div>
            </div>

            {browserResult && (
              <pre className="ds-ai-approval-diff" style={{ marginTop: 10 }}>
                {JSON.stringify(browserResult, null, 2)}
              </pre>
            )}
          </Card>

          <Card title="Installed Software Application Connectors">
            <div className="ds-servers-grid">
              {software.map((sw) => (
                <Card key={sw.connector_kind} className="ds-server-card">
                  <div className="ds-server-card__top">
                    <strong>{sw.name}</strong>
                    <Badge variant={sw.installed ? 'success' : 'neutral'}>{sw.health}</Badge>
                  </div>
                  <div className="ds-muted-text mono">{sw.method}</div>
                  <div className="ds-muted-text">Ops: {sw.supported_operations?.join(', ')}</div>
                  <div className="ds-muted-text">Limits: {sw.limitations}</div>
                </Card>
              ))}
            </div>
          </Card>

          <Card title="MCP Server Ecosystem">
            <form className="ds-form-grid" onSubmit={handleRegisterMCP}>
              <label className="ds-field">
                <span>MCP Server Name</span>
                <input className="ds-input" value={mcpForm.name} onChange={(e) => setMcpForm((p) => ({ ...p, name: e.target.value }))} required />
              </label>
              <label className="ds-field">
                <span>Transport</span>
                <select className="ds-input" value={mcpForm.connector_kind} onChange={(e) => setMcpForm((p) => ({ ...p, connector_kind: e.target.value }))}>
                  <option value="mcp_http">HTTP JSON-RPC</option>
                  <option value="mcp_stdio">Stdio Subprocess</option>
                </select>
              </label>
              <label className="ds-field">
                <span>Endpoint URL or Command</span>
                <input className="ds-input mono" value={mcpForm.endpoint_or_command} onChange={(e) => setMcpForm((p) => ({ ...p, endpoint_or_command: e.target.value }))} required />
              </label>
              <div style={{ alignSelf: 'end' }}>
                <Button type="submit" variant="primary" size="sm"><Plus size={13} /> Register MCP</Button>
              </div>
            </form>
            {integrations.length > 0 && (
              <div className="ds-table-wrap" style={{ marginTop: 12 }}>
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Transport</th>
                      <th>Status</th>
                      <th>Tools</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {integrations.map((intg) => (
                      <tr key={intg.id}>
                        <td>{intg.name}</td>
                        <td className="mono">{intg.connector_kind}</td>
                        <td><Badge variant={intg.health_status === 'connected' ? 'success' : 'neutral'}>{intg.health_status}</Badge></td>
                        <td>{intg.tools_json?.length || 0}</td>
                        <td style={{ display: 'flex', gap: 6 }}>
                          <Button variant="secondary" size="sm" onClick={async () => {
                            const updated = await testAIIntegration(intg.id);
                            setIntegrations((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
                          }}>
                            <Plug size={12} /> Test &amp; Discover
                          </Button>
                          <Button variant="ghost" size="sm" onClick={async () => {
                            const updated = await toggleAIIntegration(intg.id, !intg.enabled);
                            setIntegrations((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
                          }}>
                            {intg.enabled ? 'Disable' : 'Enable'}
                          </Button>
                          <Button variant="ghost" size="sm" onClick={async () => {
                            await deleteAIIntegration(intg.id);
                            setIntegrations((prev) => prev.filter((x) => x.id !== intg.id));
                          }}>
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

          <Card title={`Universal DevStation Tool Catalog (${tools.length})`}>
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Tool ID</th>
                    <th>Category</th>
                    <th>Risk Level</th>
                    <th>Description</th>
                  </tr>
                </thead>
                <tbody>
                  {tools.map((t) => (
                    <tr key={t.tool_id}>
                      <td className="mono"><Globe size={11} style={{ marginRight: 6 }} />{t.tool_id}</td>
                      <td>{t.category}</td>
                      <td>
                        <Badge variant={t.risk_level >= 3 ? 'error' : t.risk_level >= 2 ? 'warning' : 'success'}>
                          Level {t.risk_level}
                        </Badge>
                      </td>
                      <td>{t.description}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
