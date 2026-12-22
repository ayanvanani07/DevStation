import { AlertTriangle, Send } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  inspectOpenApiDocument,
  listProjectOpenApiDocs,
  validateOpenApiSpec,
} from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

export function ApiDocumentationViewerPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(searchParams.get('projectId') || '');
  const [docs, setDocs] = useState([]);
  const [selectedSpec, setSelectedSpec] = useState(null);
  const [customSpecText, setCustomSpecText] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [tagFilter, setTagFilter] = useState('');
  const [search, setSearch] = useState('');
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get('/projects')
      .then((res) => {
        if (!active) return;
        const list = res.data?.projects || res.data || [];
        const safe = Array.isArray(list) ? list : [];
        setProjects(safe);
        if (!projectId && safe.length > 0) setProjectId(String(safe[0].id));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [projectId]);

  useEffect(() => {
    if (!projectId) return undefined;
    let active = true;
    listProjectOpenApiDocs(Number(projectId))
      .then((list) => {
        if (!active) return;
        setDocs(Array.isArray(list) ? list : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to discover OpenAPI docs.');
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleInspectDoc = async (docId) => {
    setError(null);
    try {
      const spec = await inspectOpenApiDocument(docId);
      setSelectedSpec(spec);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to inspect OpenAPI document.');
    }
  };

  const handleValidateCustom = async () => {
    if (!customSpecText.trim()) return;
    setError(null);
    try {
      const spec = await validateOpenApiSpec(customSpecText, 'Pasted OpenAPI Spec');
      setSelectedSpec(spec);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OpenAPI validation failed.');
    }
  };

  const handleOpenInWorkbench = (endpoint) => {
    navigate('/api-workbench', {
      state: { rerunRequest: endpoint.workbench_prefill },
    });
  };

  const endpoints = (selectedSpec?.endpoints || []).filter((ep) => {
    if (methodFilter && ep.method !== methodFilter) return false;
    if (tagFilter && !(ep.tags || []).includes(tagFilter)) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return `${ep.method} ${ep.path} ${ep.summary}`.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <select
            aria-label="OpenAPI project"
            className="ds-input"
            value={projectId}
            onChange={(e) => {
              setProjectId(e.target.value);
              setSelectedSpec(null);
            }}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-quality-grid-2">
        <Card title="Discovered Project OpenAPI Documents" subtitle="JSON and YAML OpenAPI 3.x files inside registered projects.">
          {docs.length === 0 ? (
            <div className="ds-empty-state">No OpenAPI 3.x documents found in this project.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>File</th>
                    <th>Title / Version</th>
                    <th>Endpoints</th>
                    <th>Inspect</th>
                  </tr>
                </thead>
                <tbody>
                  {docs.map((d) => (
                    <tr key={d.document_id}>
                      <td className="mono" style={{ fontSize: '12px' }}>{d.file_path}</td>
                      <td>
                        <div>{d.title}</div>
                        <Badge variant={d.valid ? 'success' : 'danger'}>
                          {d.valid ? `OpenAPI ${d.openapi_version}` : 'Invalid'}
                        </Badge>
                      </td>
                      <td className="mono">{d.endpoint_count}</td>
                      <td>
                        <Button variant="secondary" size="sm" onClick={() => handleInspectDoc(d.document_id)}>
                          Inspect
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card title="Validate & Inspect Custom OpenAPI 3.x" subtitle="Paste JSON or YAML to inspect without executing any endpoints.">
          <textarea
            aria-label="Custom OpenAPI JSON or YAML"
            className="ds-doc-textarea"
            style={{ minHeight: 140, marginBottom: 8 }}
            placeholder='openapi: "3.0.3"\ninfo:\n  title: Sample API\n  version: "1.0.0"\npaths: {}'
            value={customSpecText}
            onChange={(e) => setCustomSpecText(e.target.value)}
          />
          <Button variant="primary" size="sm" onClick={handleValidateCustom}>
            Validate & Inspect Spec
          </Button>
        </Card>
      </div>

      {selectedSpec && (
        <Card
          title={`${selectedSpec.title} (${selectedSpec.openapi_version})`}
          subtitle={`${selectedSpec.endpoint_count} endpoints • Servers: ${(selectedSpec.servers || []).join(', ') || 'Relative'}`}
          action={
            <div className="ds-quality-toolbar">
              <input
                type="text"
                className="ds-input"
                placeholder="Search endpoints..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <select aria-label="Filter by method" className="ds-input" value={methodFilter} onChange={(e) => setMethodFilter(e.target.value)}>
                <option value="">All Methods</option>
                <option value="GET">GET</option>
                <option value="POST">POST</option>
                <option value="PUT">PUT</option>
                <option value="PATCH">PATCH</option>
                <option value="DELETE">DELETE</option>
              </select>
              <select aria-label="Filter by tag" className="ds-input" value={tagFilter} onChange={(e) => setTagFilter(e.target.value)}>
                <option value="">All Tags</option>
                {(selectedSpec.tags || []).map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
          }
        >
          {selectedSpec.errors && selectedSpec.errors.length > 0 && (
            <div className="ds-form__error" style={{ marginBottom: 12 }}>
              Validation errors: {selectedSpec.errors.join(' | ')}
            </div>
          )}
          {selectedSpec.unsupported_features && selectedSpec.unsupported_features.length > 0 && (
            <div style={{ marginBottom: 12, fontSize: '12px', color: 'var(--text-secondary)' }}>
              Unsupported/Notice: {selectedSpec.unsupported_features.join(' | ')}
            </div>
          )}
          {endpoints.length === 0 ? (
            <div className="ds-empty-state">No endpoints match current filters.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {endpoints.map((ep) => (
                <div key={ep.id} style={{ border: '1px solid var(--border-primary)', borderRadius: 8, padding: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <Badge variant="neutral">{ep.method}</Badge>
                      <strong className="mono">{ep.path}</strong>
                      <span style={{ color: 'var(--text-secondary)', fontSize: '13px' }}>{ep.summary}</span>
                    </div>
                    <Button variant="secondary" size="sm" onClick={() => handleOpenInWorkbench(ep)}>
                      <Send size={12} />
                      <span>Open in API Workbench</span>
                    </Button>
                  </div>
                  {ep.parameters && ep.parameters.length > 0 && (
                    <div style={{ marginTop: 8, fontSize: '12px' }}>
                      Params: <span className="mono">{ep.parameters.map((p) => `${p.name} (${p.location}${p.required ? '*' : ''})`).join(', ')}</span>
                    </div>
                  )}
                  {ep.security && ep.security.length > 0 && (
                    <div style={{ marginTop: 4, fontSize: '12px', color: 'var(--text-muted)' }}>
                      Security: <span className="mono">{ep.security.join(', ')}</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
