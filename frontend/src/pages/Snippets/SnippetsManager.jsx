import { AlertTriangle, Copy, Download, Plus, Star, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  createSnippet,
  deleteSnippet,
  exportSnippets,
  listSnippets,
  updateSnippet,
} from '../../services/documentationService';
import { DocNav } from '../Documentation/DocNav';
import '../Documentation/Documentation.css';

export function SnippetsManagerPage() {
  const { snippetId } = useParams();

  const [projects, setProjects] = useState([]);
  const [snippets, setSnippets] = useState([]);
  const [search, setSearch] = useState('');
  const [languageFilter, setLanguageFilter] = useState('');
  const [favoritesOnly, setFavoritesOnly] = useState(false);

  const [editingId, setEditingId] = useState(null);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [language, setLanguage] = useState('javascript');
  const [tagsText, setTagsText] = useState('');
  const [projectId, setProjectId] = useState('');
  const [codeContent, setCodeContent] = useState('');

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get('/projects'), listSnippets()])
      .then(([projRes, snipRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        setProjects(Array.isArray(plist) ? plist : []);
        const slist = Array.isArray(snipRes) ? snipRes : [];
        setSnippets(slist);
        if (snippetId) {
          const match = slist.find((s) => String(s.id) === String(snippetId));
          if (match) {
            setEditingId(match.id);
            setTitle(match.title);
            setDescription(match.description || '');
            setLanguage(match.language);
            setTagsText((match.tags || []).join(', '));
            setProjectId(match.project_id ? String(match.project_id) : '');
            setCodeContent(match.code_content);
          }
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load snippets.');
      });
    return () => {
      active = false;
    };
  }, [snippetId]);

  const reloadSnippets = async (q = search, lang = languageFilter, fav = favoritesOnly) => {
    try {
      const list = await listSnippets({
        search: q || undefined,
        language: lang || undefined,
        favorites_only: fav || undefined,
      });
      setSnippets(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to filter snippets.');
    }
  };

  const resetForm = () => {
    setEditingId(null);
    setTitle('');
    setDescription('');
    setLanguage('javascript');
    setTagsText('');
    setProjectId('');
    setCodeContent('');
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!title.trim() || !codeContent.trim()) return;
    setError(null);
    const payload = {
      title: title.trim(),
      description: description.trim() || null,
      language: language.trim() || 'plaintext',
      code_content: codeContent,
      tags: tagsText.split(',').map((t) => t.trim()).filter(Boolean),
      project_id: projectId ? Number(projectId) : null,
    };
    try {
      if (editingId) {
        await updateSnippet(editingId, payload);
      } else {
        await createSnippet(payload);
      }
      resetForm();
      await reloadSnippets();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save snippet.');
    }
  };

  const handleToggleFavorite = async (snip) => {
    try {
      await updateSnippet(snip.id, { is_favorite: !snip.is_favorite });
      await reloadSnippets();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update favorite.');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteSnippet(deleteTarget.id);
      if (editingId === deleteTarget.id) resetForm();
      setDeleteTarget(null);
      await reloadSnippets();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete snippet.');
    }
  };

  const handleCopy = async (snip) => {
    try {
      await navigator.clipboard.writeText(snip.code_content);
      setCopiedId(snip.id);
      window.setTimeout(() => setCopiedId(null), 1500);
    } catch {
      setError('Clipboard copy failed.');
    }
  };

  const handleExport = async () => {
    try {
      const res = await exportSnippets('json');
      const blob = new Blob([res.content], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'devstation-snippets.json';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    }
  };

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <Button variant="secondary" size="sm" onClick={handleExport}>
            <Download size={12} />
            <span>Export JSON</span>
          </Button>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-doc-split">
        <Card title={editingId ? 'Edit Snippet' : 'New Code Snippet'} subtitle="Snippets are stored locally and never executed automatically.">
          <form onSubmit={handleSave} className="ds-form">
            <input
              type="text"
              className="ds-input"
              aria-label="Snippet title"
              placeholder="Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
            <input
              type="text"
              className="ds-input"
              placeholder="Description (optional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            <select aria-label="Snippet language" className="ds-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
              <option value="javascript">JavaScript</option>
              <option value="typescript">TypeScript</option>
              <option value="python">Python</option>
              <option value="sql">SQL</option>
              <option value="bash">Bash / Shell</option>
              <option value="yaml">YAML</option>
              <option value="json">JSON</option>
              <option value="plaintext">Plain Text</option>
            </select>
            <input
              type="text"
              className="ds-input"
              placeholder="Tags (comma separated)"
              value={tagsText}
              onChange={(e) => setTagsText(e.target.value)}
            />
            <select aria-label="Snippet project" className="ds-input" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">Global (no project)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <textarea
              aria-label="Snippet code content"
              className="ds-doc-textarea"
              style={{ minHeight: 180 }}
              placeholder="Paste snippet code..."
              value={codeContent}
              onChange={(e) => setCodeContent(e.target.value)}
              required
            />
            <div className="ds-table__actions">
              <Button variant="primary" size="sm" type="submit">
                <Plus size={12} />
                <span>{editingId ? 'Update Snippet' : 'Save Snippet'}</span>
              </Button>
              {editingId && (
                <Button variant="secondary" size="sm" onClick={resetForm}>
                  Cancel Edit
                </Button>
              )}
            </div>
          </form>
        </Card>

        <Card
          title="Snippet Library"
          subtitle={`${snippets.length} snippet${snippets.length === 1 ? '' : 's'}`}
          action={
            <div className="ds-quality-toolbar">
              <input
                type="text"
                className="ds-input"
                placeholder="Search snippets..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  reloadSnippets(e.target.value, languageFilter, favoritesOnly);
                }}
              />
              <input
                type="text"
                className="ds-input"
                placeholder="Language (python, sql...)"
                value={languageFilter}
                onChange={(e) => {
                  setLanguageFilter(e.target.value);
                  reloadSnippets(search, e.target.value, favoritesOnly);
                }}
              />
              <label className="ds-checkbox">
                <input
                  type="checkbox"
                  checked={favoritesOnly}
                  onChange={(e) => {
                    setFavoritesOnly(e.target.checked);
                    reloadSnippets(search, languageFilter, e.target.checked);
                  }}
                />
                <span>Favorites</span>
              </label>
            </div>
          }
        >
          {snippets.length === 0 ? (
            <div className="ds-empty-state">No snippets stored matching these filters.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {snippets.map((snip) => (
                <div key={snip.id} style={{ border: '1px solid var(--border-primary)', borderRadius: 8, padding: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                    <div>
                      <strong>{snip.title}</strong>
                      <Badge variant="neutral" style={{ marginLeft: 8 }}>{snip.language}</Badge>
                      {snip.project_name && <span style={{ marginLeft: 8, fontSize: '12px', color: 'var(--text-muted)' }}>{snip.project_name}</span>}
                    </div>
                    <div className="ds-table__actions">
                      <Button variant="secondary" size="sm" aria-label={`Favorite ${snip.title}`} onClick={() => handleToggleFavorite(snip)}>
                        <Star size={12} fill={snip.is_favorite ? 'currentColor' : 'none'} />
                      </Button>
                      <Button variant="secondary" size="sm" onClick={() => handleCopy(snip)}>
                        <Copy size={12} />
                        <span>{copiedId === snip.id ? 'Copied' : 'Copy'}</span>
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setEditingId(snip.id);
                          setTitle(snip.title);
                          setDescription(snip.description || '');
                          setLanguage(snip.language);
                          setTagsText((snip.tags || []).join(', '));
                          setProjectId(snip.project_id ? String(snip.project_id) : '');
                          setCodeContent(snip.code_content);
                        }}
                      >
                        Edit
                      </Button>
                      <Button variant="secondary" size="sm" aria-label={`Delete ${snip.title}`} onClick={() => setDeleteTarget(snip)}>
                        <Trash2 size={12} />
                      </Button>
                    </div>
                  </div>
                  {snip.description && <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: 6 }}>{snip.description}</div>}
                  <pre className="ds-quality-output" style={{ maxHeight: 160 }}>{snip.code_content}</pre>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Code Snippet"
        message={`Permanently delete snippet '${deleteTarget?.title || ''}'?`}
        confirmLabel="Delete Snippet"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
