import { AlertTriangle, Code, FileText, Pencil, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  getProjectConfigurations,
  getProjectDocTree,
  listProjectDocFiles,
  openProjectExternalEditor,
  readDocFile,
  refreshProjectDocFiles,
} from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

function TreeBranch({ nodes, selectedPath, onSelect }) {
  return (
    <div style={{ paddingLeft: 8 }}>
      {nodes.map((node) => {
        if (node.node_type === 'directory') {
          return (
            <div key={node.path} style={{ marginTop: 4 }}>
              <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-secondary)', padding: '3px 4px' }}>
                {node.name}/
              </div>
              <TreeBranch nodes={node.children || []} selectedPath={selectedPath} onSelect={onSelect} />
            </div>
          );
        }
        return (
          <button
            key={node.path}
            type="button"
            onClick={() => onSelect(node.path)}
            className={`ds-doc-tree-item ${selectedPath === node.path ? 'is-selected' : ''}`}
            style={{ width: '100%', textAlign: 'left', background: 'transparent', border: 'none' }}
          >
            <span className="mono" style={{ fontSize: '12px' }}>{node.name}</span>
            <Badge variant="neutral">{node.category}</Badge>
          </button>
        );
      })}
    </div>
  );
}

export function DocumentationExplorerPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [selectedId, setSelectedId] = useState(projectId ? Number(projectId) : null);
  const [ignoreDirs, setIgnoreDirs] = useState('');
  const [discovery, setDiscovery] = useState(null);
  const [tree, setTree] = useState([]);
  const [configs, setConfigs] = useState([]);
  const [activeTab, setActiveTab] = useState('docs'); // docs | configs
  const [docView, setDocView] = useState(null);
  const [loading, setLoading] = useState(false);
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
        if (!projectId && safe.length > 0) setSelectedId(safe[0].id);
      })
      .catch(() => {
        if (active) setProjects([]);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const effectiveId = projectId ? Number(projectId) : selectedId;

  useEffect(() => {
    if (!effectiveId) return undefined;
    let active = true;
    Promise.all([
      listProjectDocFiles(effectiveId),
      getProjectDocTree(effectiveId),
      getProjectConfigurations(effectiveId),
    ])
      .then(([disc, tr, cfgs]) => {
        if (!active) return;
        setDiscovery(disc);
        setTree(Array.isArray(tr) ? tr : []);
        setConfigs(Array.isArray(cfgs) ? cfgs : []);
        setDocView(null);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to discover project docs.');
      });
    return () => {
      active = false;
    };
  }, [effectiveId]);

  const handleRefresh = async () => {
    if (!effectiveId) return;
    setLoading(true);
    setError(null);
    try {
      const [disc, tr, cfgs] = await Promise.all([
        refreshProjectDocFiles(effectiveId, ignoreDirs),
        getProjectDocTree(effectiveId, ignoreDirs),
        getProjectConfigurations(effectiveId),
      ]);
      setDiscovery(disc);
      setTree(Array.isArray(tr) ? tr : []);
      setConfigs(Array.isArray(cfgs) ? cfgs : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Refresh failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectFile = async (relPath) => {
    if (!effectiveId) return;
    setError(null);
    try {
      const content = await readDocFile(effectiveId, relPath);
      setDocView(content);
      setActiveTab('docs');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to open documentation file.');
    }
  };

  const handleOpenExternal = async () => {
    if (!effectiveId) return;
    try {
      await openProjectExternalEditor(effectiveId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No external editor found.');
    }
  };

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <div className="ds-quality-toolbar">
            {projects.length > 0 && (
              <select
                aria-label="Select documentation project"
                className="ds-input"
                value={effectiveId || ''}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedId(id);
                  navigate(`/documentation/projects/${id}`);
                }}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            )}
            <input
              type="text"
              className="ds-input"
              placeholder="Extra ignored dirs (comma-sep)"
              value={ignoreDirs}
              onChange={(e) => setIgnoreDirs(e.target.value)}
            />
            <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={!effectiveId || loading}>
              <RefreshCw size={13} />
              <span>{loading ? 'Scanning...' : 'Refresh'}</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleOpenExternal} disabled={!effectiveId}>
              <Code size={13} />
              <span>External Editor</span>
            </Button>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {!effectiveId ? (
        <Card title="Project Documentation Explorer">
          <div className="ds-empty-state">Register a project first to browse documentation files.</div>
        </Card>
      ) : (
        <div className="ds-doc-split">
          <Card
            title="Files"
            subtitle={discovery ? `${discovery.total_files} discovered` : 'Scanning...'}
            action={
              <div className="ds-table__actions">
                <button
                  type="button"
                  className={`ds-quality-tab ${activeTab === 'docs' ? 'is-active' : ''}`}
                  onClick={() => setActiveTab('docs')}
                >
                  Docs
                </button>
                <button
                  type="button"
                  className={`ds-quality-tab ${activeTab === 'configs' ? 'is-active' : ''}`}
                  onClick={() => setActiveTab('configs')}
                >
                  Configs ({configs.length})
                </button>
              </div>
            }
          >
            {tree.length === 0 ? (
              <div className="ds-empty-state">No documentation files found in this project.</div>
            ) : (
              <TreeBranch
                nodes={tree}
                selectedPath={docView?.file_path}
                onSelect={handleSelectFile}
              />
            )}
          </Card>

          {activeTab === 'configs' ? (
            <Card
              title="Project Configuration & Environment Docs"
              subtitle="Read-only inspection of manifests and .env.example templates (secrets in .env are never displayed)."
            >
              {configs.length === 0 ? (
                <div className="ds-empty-state">No recognized configuration files discovered.</div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                  {configs.map((cfg) => (
                    <div key={cfg.file_path} style={{ border: '1px solid var(--border-primary)', borderRadius: 8, padding: 12 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                        <strong className="mono">{cfg.file_path}</strong>
                        <Badge variant="neutral">{cfg.config_type}</Badge>
                      </div>
                      {cfg.explanations.length > 0 && (
                        <div className="ds-table-wrap" style={{ marginBottom: 8 }}>
                          <table className="ds-table">
                            <thead>
                              <tr>
                                <th>Field / Variable</th>
                                <th>Explanation</th>
                                <th>Preview / Example</th>
                              </tr>
                            </thead>
                            <tbody>
                              {cfg.explanations.map((ex) => (
                                <tr key={ex.field}>
                                  <td className="mono">{ex.field}</td>
                                  <td>{ex.explanation}</td>
                                  <td className="mono" style={{ fontSize: '12px' }}>{ex.value_preview || '—'}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                      <pre className="ds-quality-output" style={{ maxHeight: 180 }}>{cfg.content}</pre>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          ) : !docView ? (
            <Card title="Document Preview" subtitle="Select a file from the left tree to inspect.">
              <div className="ds-empty-state">
                <FileText size={20} style={{ marginBottom: 8 }} />
                <div>Opening a document is read-only and never modifies source files.</div>
              </div>
            </Card>
          ) : (
            <Card
              title={docView.file_path}
              subtitle={`${docView.size_bytes} bytes • Modified ${new Date(docView.modified_at).toLocaleString()}`}
              action={
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    navigate(
                      `/documentation/editor?projectId=${docView.project_id}&path=${encodeURIComponent(docView.file_path)}`
                    )
                  }
                >
                  <Pencil size={12} />
                  <span>Open in Editor</span>
                </Button>
              }
            >
              {docView.sanitized_html ? (
                <div
                  className="ds-md-preview"
                  dangerouslySetInnerHTML={{ __html: docView.sanitized_html }}
                />
              ) : (
                <pre className="ds-quality-output">{docView.content}</pre>
              )}
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
