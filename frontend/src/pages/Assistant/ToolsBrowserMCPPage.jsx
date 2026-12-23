import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Globe,
  Plug,
  Plus,
  Search,
  Shield,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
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

  const [catalogSearch, setCatalogSearch] = useState('');
  const [catalogCategory, setCatalogCategory] = useState('all');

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

  const categories = useMemo(() => {
    const set = new Set(tools.map((t) => t.category).filter(Boolean));
    return ['all', ...Array.from(set).sort()];
  }, [tools]);

  const filteredTools = useMemo(() => {
    const q = catalogSearch.trim().toLowerCase();
    return tools.filter((t) => {
      if (catalogCategory !== 'all' && t.category !== catalogCategory) return false;
      if (!q) return true;
      return (
        t.tool_id.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q) ||
        t.category.toLowerCase().includes(q)
      );
    });
  }, [tools, catalogSearch, catalogCategory]);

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
      setMcpForm({
        name: '',
        connector_kind: 'mcp_http',
        endpoint_or_command: 'http://127.0.0.1:3333/mcp',
      });
      setNotice(
        `Registered MCP server '${created.name}'. Click "Test & Discover" to inspect untrusted tools.`
      );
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
            Scoped Chrome/Edge website inspection, software connectors, MCP discovery, and registered
            DevStation tools.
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
          <button type="button" className="ds-ai-banner__close" onClick={() => setError(null)} aria-label="Dismiss error">
            <X size={14} />
          </button>
        </div>
      )}

      {notice && (
        <div className="ds-ai-banner is-info" role="status">
          <span className="ds-ai-banner__main">
            <CheckCircle2 size={15} />
            <span>{notice}</span>
          </span>
          <button type="button" className="ds-ai-banner__close" onClick={() => setNotice(null)} aria-label="Dismiss notice">
            <X size={14} />
          </button>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" count={3} label="Loading Universal AI tools, browser control, and MCP integrations..." />
      ) : (
        <>
          <Card
            title="Website & Browser Control (CDP)"
            subtitle={`Detected browser binary: ${browserStatus?.executable || 'Not detected'} · Strictly restricted to allowlisted domains`}
          >
            <form className="ds-ai-inline-form" onSubmit={handleAddDomain}>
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
              <label className={`ds-ai-toggle-compact ${allowInteract ? 'is-active' : ''}`}>
                <input
                  type="checkbox"
                  checked={allowInteract}
                  onChange={(e) => setAllowInteract(e.target.checked)}
                />
                <span>Allow click/fill (blocks passwords/payments)</span>
              </label>
              <Button type="submit" variant="primary" size="sm">
                <Shield size={13} />
                <span>Allow Domain</span>
              </Button>
            </form>

            {browserPerms.length > 0 && (
              <div className="ds-ai-domain-section">
                <span className="ds-ai-section-label">Allowlisted Domains</span>
                <div className="ds-ai-domain-list">
                  {browserPerms.map((bp) => (
                    <span key={bp.id} className="ds-ai-domain-chip">
                      <span className="mono">{bp.domain_pattern}</span>
                      <span className={`ds-ai-domain-chip__mode ${bp.allow_interact ? 'is-interact' : ''}`}>
                        {bp.allow_interact ? 'interact' : 'read'}
                      </span>
                      <button
                        type="button"
                        className="ds-ai-domain-chip__revoke"
                        onClick={async () => {
                          setError(null);
                          try {
                            await deleteBrowserPermission(bp.id);
                            setBrowserPerms((prev) => prev.filter((x) => x.id !== bp.id));
                          } catch (err) {
                            setError(normalizeApiError(err));
                          }
                        }}
                        title="Revoke domain"
                        aria-label={`Revoke domain ${bp.domain_pattern}`}
                      >
                        <Trash2 size={11} />
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="ds-ai-inline-form is-url">
              <label className="ds-field">
                <span>Authorized URL to Inspect</span>
                <input
                  className="ds-input mono"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                />
              </label>
              <div className="ds-ai-btn-row">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={browserBusy}
                  onClick={() => handleBrowserInspect('inspect')}
                >
                  <Search size={13} />
                  <span>{browserBusy ? 'Inspecting...' : 'Inspect Page'}</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={browserBusy}
                  onClick={() => handleBrowserInspect('screenshot')}
                >
                  <Camera size={13} />
                  <span>Screenshot</span>
                </Button>
              </div>
            </div>

            {browserResult && (
              <div className="ds-ai-result-surface">
                <div className="ds-ai-result-surface__bar">
                  <span className="mono">{browserResult.url || targetUrl}</span>
                  <Button variant="ghost" size="sm" onClick={() => setBrowserResult(null)}>
                    Clear
                  </Button>
                </div>
                <pre className="ds-ai-approval-diff">
                  {JSON.stringify(browserResult, null, 2)}
                </pre>
              </div>
            )}
          </Card>

          <Card title="Installed Software Application Connectors">
            <div className="ds-ai-card-grid">
              {software.map((sw) => (
                <div key={sw.connector_kind} className="ds-ai-provider-card">
                  <div className="ds-ai-provider-card__top">
                    <strong>{sw.name}</strong>
                    <Badge variant={sw.installed ? 'success' : 'neutral'}>{sw.health}</Badge>
                  </div>
                  <div className="ds-ai-provider-card__url">{sw.method}</div>
                  <div className="ds-ai-connector-ops">
                    {(sw.supported_operations || []).map((op) => (
                      <span key={op} className="ds-ai-chip">
                        {op}
                      </span>
                    ))}
                  </div>
                  <div className="ds-ai-connector-limit">
                    <span>Limits: {sw.limitations}</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card title="MCP Server Ecosystem">
            <form className="ds-ai-inline-form is-mcp" onSubmit={handleRegisterMCP}>
              <label className="ds-field">
                <span>MCP Server Name</span>
                <input
                  className="ds-input"
                  value={mcpForm.name}
                  onChange={(e) => setMcpForm((p) => ({ ...p, name: e.target.value }))}
                  required
                />
              </label>
              <label className="ds-field">
                <span>Transport</span>
                <select
                  className="ds-input"
                  value={mcpForm.connector_kind}
                  onChange={(e) => setMcpForm((p) => ({ ...p, connector_kind: e.target.value }))}
                >
                  <option value="mcp_http">HTTP JSON-RPC</option>
                  <option value="mcp_stdio">Stdio Subprocess</option>
                </select>
              </label>
              <label className="ds-field">
                <span>Endpoint URL or Command</span>
                <input
                  className="ds-input mono"
                  value={mcpForm.endpoint_or_command}
                  onChange={(e) => setMcpForm((p) => ({ ...p, endpoint_or_command: e.target.value }))}
                  required
                />
              </label>
              <Button type="submit" variant="primary" size="sm">
                <Plus size={13} />
                <span>Register MCP</span>
              </Button>
            </form>

            {integrations.length > 0 && (
              <div className="ds-ai-table-scroll ds-ai-table-gap">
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
                      <tr key={intg.id} className="ds-ai-table-row">
                        <td>
                          <strong>{intg.name}</strong>
                          <div className="ds-ai-mcp-endpoint">{intg.endpoint_or_command}</div>
                        </td>
                        <td className="mono">{intg.connector_kind}</td>
                        <td>
                          <Badge variant={intg.health_status === 'connected' ? 'success' : 'neutral'}>
                            {intg.health_status}
                          </Badge>
                        </td>
                        <td className="mono">{intg.tools_json?.length || 0}</td>
                        <td>
                          <div className="ds-ai-table-actions">
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={async () => {
                                setError(null);
                                try {
                                  const updated = await testAIIntegration(intg.id);
                                  setIntegrations((prev) =>
                                    prev.map((x) => (x.id === updated.id ? updated : x))
                                  );
                                } catch (err) {
                                  setError(normalizeApiError(err));
                                }
                              }}
                            >
                              <Plug size={12} />
                              <span>Test &amp; Discover</span>
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={async () => {
                                setError(null);
                                try {
                                  const updated = await toggleAIIntegration(intg.id, !intg.enabled);
                                  setIntegrations((prev) =>
                                    prev.map((x) => (x.id === updated.id ? updated : x))
                                  );
                                } catch (err) {
                                  setError(normalizeApiError(err));
                                }
                              }}
                            >
                              {intg.enabled ? 'Disable' : 'Enable'}
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              className="ds-ai-icon-btn is-danger"
                              onClick={async () => {
                                setError(null);
                                try {
                                  await deleteAIIntegration(intg.id);
                                  setIntegrations((prev) => prev.filter((x) => x.id !== intg.id));
                                } catch (err) {
                                  setError(normalizeApiError(err));
                                }
                              }}
                              aria-label={`Delete MCP ${intg.name}`}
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

          <Card title={`Universal DevStation Tool Catalog (${tools.length})`}>
            <div className="ds-ai-catalog-toolbar">
              <div className="ds-ai-btn-row ds-ai-catalog-search">
                <input
                  className="ds-input"
                  value={catalogSearch}
                  onChange={(e) => setCatalogSearch(e.target.value)}
                  placeholder="Search tools or descriptions..."
                  aria-label="Search tool catalog"
                />
                <select
                  className="ds-input"
                  value={catalogCategory}
                  onChange={(e) => setCatalogCategory(e.target.value)}
                  aria-label="Filter tool category"
                >
                  {categories.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>
              <span className="ds-ai-catalog-meta">
                Showing {filteredTools.length} / {tools.length}
              </span>
            </div>

            <div className="ds-ai-table-scroll">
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
                  {filteredTools.map((t) => (
                    <tr key={t.tool_id} className="ds-ai-table-row">
                      <td className="mono">
                        <span className="ds-ai-tool-id">
                          <Globe size={12} aria-hidden="true" />
                          <span>{t.tool_id}</span>
                        </span>
                      </td>
                      <td>{t.category}</td>
                      <td>
                        <Badge
                          variant={
                            t.risk_level >= 3 ? 'error' : t.risk_level >= 2 ? 'warning' : 'success'
                          }
                        >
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
