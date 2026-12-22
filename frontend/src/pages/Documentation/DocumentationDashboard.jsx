import { AlertTriangle, ExternalLink, FileText, Search, Sparkles } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  listProjectDocFiles,
  listRecentDocHistory,
  searchDocumentation,
} from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

export function DocumentationDashboardPage() {
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [counts, setCounts] = useState({});
  const [recentHistory, setRecentHistory] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [fileTypeFilter, setFileTypeFilter] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get('/projects'), listRecentDocHistory(null, 12)])
      .then(([projRes, histRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        const safeProjects = Array.isArray(plist) ? plist : [];
        setProjects(safeProjects);
        setRecentHistory(Array.isArray(histRes) ? histRes : []);
        setError(null);

        safeProjects.slice(0, 6).forEach((proj) => {
          listProjectDocFiles(proj.id)
            .then((disc) => {
              if (!active) return;
              setCounts((prev) => ({
                ...prev,
                [proj.id]: {
                  total: disc.total_files,
                  markdown: disc.markdown_count,
                  openapi: disc.openapi_count,
                  config: disc.config_count,
                },
              }));
            })
            .catch(() => {});
        });
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load documentation dashboard.');
      });

    return () => {
      active = false;
    };
  }, []);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) {
      setSearchResults(null);
      return;
    }
    setSearching(true);
    setError(null);
    try {
      const res = await searchDocumentation(searchQuery.trim(), {
        file_type: fileTypeFilter || undefined,
      });
      setSearchResults(Array.isArray(res) ? res : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Documentation search failed.');
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <Link to="/documentation/generator">
            <Button variant="primary" size="sm">
              <Sparkles size={13} />
              <span>Generate Docs</span>
            </Button>
          </Link>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title="Search Project Documentation, Snippets & APIs"
        subtitle="Searches headings, sanitized excerpts, code snippets, and validated OpenAPI endpoints without indexing secrets."
      >
        <form onSubmit={handleSearch} className="ds-quality-toolbar">
          <input
            type="text"
            className="ds-input"
            aria-label="Search documentation"
            placeholder="Search headings, Markdown content, snippets, endpoints..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ minWidth: 320 }}
          />
          <select
            aria-label="Filter search by type"
            className="ds-input"
            value={fileTypeFilter}
            onChange={(e) => setFileTypeFilter(e.target.value)}
          >
            <option value="">All Sources</option>
            <option value="markdown">Markdown Docs</option>
            <option value="reference">Reference Files</option>
            <option value="openapi">OpenAPI Endpoints</option>
            <option value="snippet">Code Snippets</option>
          </select>
          <Button variant="primary" size="sm" type="submit" disabled={searching}>
            <Search size={13} />
            <span>{searching ? 'Searching...' : 'Search'}</span>
          </Button>
        </form>

        {searchResults !== null && (
          <div style={{ marginTop: 14 }}>
            {searchResults.length === 0 ? (
              <div className="ds-empty-state">No matches found for &ldquo;{searchQuery}&rdquo;.</div>
            ) : (
              <div className="ds-table-wrap">
                <table className="ds-table">
                  <thead>
                    <tr>
                      <th>Source</th>
                      <th>Title</th>
                      <th>Project / File</th>
                      <th>Context</th>
                      <th>Open</th>
                    </tr>
                  </thead>
                  <tbody>
                    {searchResults.map((item, idx) => (
                      <tr key={`${item.source_type}-${item.file_path || item.snippet_id}-${idx}`}>
                        <td><Badge variant="neutral">{item.source_type}</Badge></td>
                        <td><strong>{item.title}</strong></td>
                        <td className="mono" style={{ fontSize: '12px' }}>
                          {item.project_name ? `${item.project_name}: ` : ''}
                          {item.file_path || `Snippet #${item.snippet_id}`}
                        </td>
                        <td style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                          {item.matched_context}
                        </td>
                        <td>
                          {item.source_type === 'snippet' ? (
                            <Link to={`/snippets/${item.snippet_id}`}>
                              <Button variant="secondary" size="sm">Open</Button>
                            </Link>
                          ) : item.source_type === 'openapi' ? (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => navigate(`/documentation/api?projectId=${item.project_id}`)}
                            >
                              API Docs
                            </Button>
                          ) : (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() =>
                                navigate(
                                  `/documentation/viewer?projectId=${item.project_id}&path=${encodeURIComponent(item.file_path)}`
                                )
                              }
                            >
                              View
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </Card>

      <Card title="Registered Projects Documentation" subtitle="Click any project to explore its documentation, OpenAPI specs, and non-secret configs.">
        {projects.length === 0 ? (
          <div className="ds-empty-state">No registered DevStation projects found.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Markdown / Reference</th>
                  <th>OpenAPI</th>
                  <th>Configs</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {projects.map((p) => {
                  const c = counts[p.id];
                  return (
                    <tr key={p.id}>
                      <td>
                        <Link to={`/documentation/projects/${p.id}`} className="ds-link">
                          <strong>{p.name}</strong>
                        </Link>
                        <div className="mono" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          {p.path}
                        </div>
                      </td>
                      <td className="mono">{c ? c.markdown : '—'}</td>
                      <td className="mono">{c ? c.openapi : '—'}</td>
                      <td className="mono">{c ? c.config : '—'}</td>
                      <td>
                        <div className="ds-table__actions">
                          <Link to={`/documentation/projects/${p.id}`}>
                            <Button variant="secondary" size="sm">
                              <ExternalLink size={12} />
                              <span>Explore</span>
                            </Button>
                          </Link>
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

      <Card title="Recent Documentation Activity" subtitle="Recently opened, created, or edited documents.">
        {recentHistory.length === 0 ? (
          <div className="ds-empty-state">No documentation files have been opened or edited yet.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Project</th>
                  <th>Action</th>
                  <th>Open</th>
                </tr>
              </thead>
              <tbody>
                {recentHistory.map((h) => (
                  <tr key={h.id}>
                    <td className="mono" style={{ fontSize: '12px' }}>
                      <FileText size={12} style={{ marginRight: 6 }} />
                      {h.file_path}
                    </td>
                    <td>{h.project_name || `Project ${h.project_id}`}</td>
                    <td><Badge variant="neutral">{h.action}</Badge></td>
                    <td>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          navigate(
                            `/documentation/editor?projectId=${h.project_id}&path=${encodeURIComponent(h.file_path)}`
                          )
                        }
                      >
                        Edit
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
