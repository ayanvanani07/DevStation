import { AlertTriangle, Download, Save } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  previewMarkdown,
  readDocFile,
  saveDocFile,
} from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

export function MarkdownEditorPage() {
  const [searchParams] = useSearchParams();
  const initialProject = searchParams.get('projectId') || '';
  const initialPath = searchParams.get('path') || 'README.md';

  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(initialProject);
  const [filePath, setFilePath] = useState(initialPath);
  const [content, setContent] = useState('# New Document\n\nWrite GitHub-Flavored Markdown here.\n');
  const [savedContent, setSavedContent] = useState('# New Document\n\nWrite GitHub-Flavored Markdown here.\n');
  const [previewHtml, setPreviewHtml] = useState('');
  const [blockedNotes, setBlockedNotes] = useState([]);
  const [viewMode, setViewMode] = useState('split'); // split | edit | preview
  const [confirmOverwrite, setConfirmOverwrite] = useState(false);
  const [pendingLoad, setPendingLoad] = useState(null);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState(null);
  const [error, setError] = useState(null);

  const isDirty = content !== savedContent;

  useEffect(() => {
    let active = true;
    apiClient
      .get('/projects')
      .then((res) => {
        if (!active) return;
        const list = res.data?.projects || res.data || [];
        const safe = Array.isArray(list) ? list : [];
        setProjects(safe);
        if (!initialProject && safe.length > 0) setProjectId(String(safe[0].id));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [initialProject]);

  useEffect(() => {
    if (!initialProject || !initialPath) return undefined;
    let active = true;
    readDocFile(Number(initialProject), initialPath)
      .then((doc) => {
        if (!active) return;
        setContent(doc.content);
        setSavedContent(doc.content);
        setPreviewHtml(doc.sanitized_html || '');
        setBlockedNotes(doc.blocked_elements || []);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load file.');
      });
    return () => {
      active = false;
    };
  }, [initialProject, initialPath]);

  useEffect(() => {
    let active = true;
    const handle = window.setTimeout(() => {
      previewMarkdown({
        content,
        project_id: projectId ? Number(projectId) : null,
        allow_external_images: false,
      })
        .then((res) => {
          if (!active) return;
          setPreviewHtml(res.sanitized_html);
          setBlockedNotes(res.blocked_elements || []);
        })
        .catch(() => {});
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(handle);
    };
  }, [content, projectId]);

  // Warn before browser/Electron window unload with unsaved changes
  useEffect(() => {
    if (!isDirty) return undefined;
    const handler = (e) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [isDirty]);

  const applyFormatSnippet = (snippet) => {
    setContent((prev) => `${prev}${prev.endsWith('\n') || !prev ? '' : '\n'}${snippet}\n`);
  };

  const handleLoadFile = async (forceDiscard = false) => {
    if (!projectId || !filePath.trim()) return;
    if (isDirty && !forceDiscard) {
      setPendingLoad({ projectId: Number(projectId), filePath: filePath.trim() });
      return;
    }
    setPendingLoad(null);
    setError(null);
    setStatusMessage(null);
    try {
      const doc = await readDocFile(Number(projectId), filePath.trim());
      setContent(doc.content);
      setSavedContent(doc.content);
      setPreviewHtml(doc.sanitized_html || '');
      setStatusMessage(`Loaded ${doc.file_path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load file.');
    }
  };

  const handleSave = async (overwriteConfirmed = false) => {
    if (!projectId || !filePath.trim()) {
      setError('Select a project and enter a relative Markdown file path.');
      return;
    }
    setSaving(true);
    setError(null);
    setStatusMessage(null);
    try {
      const res = await saveDocFile({
        project_id: Number(projectId),
        file_path: filePath.trim(),
        content,
        confirm_overwrite: overwriteConfirmed,
      });
      setSavedContent(content);
      setConfirmOverwrite(false);
      setStatusMessage(`Saved ${res.file_path} cleanly.`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Save failed.';
      if (msg.toLowerCase().includes('already exists') || msg.toLowerCase().includes('confirm_overwrite')) {
        setConfirmOverwrite(true);
      } else {
        setError(msg);
      }
    } finally {
      setSaving(false);
    }
  };

  const handleExportMarkdown = () => {
    const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filePath.split('/').pop() || 'document.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <div className="ds-quality-toolbar">
            {isDirty ? (
              <Badge variant="warning">Unsaved Changes</Badge>
            ) : (
              <Badge variant="success">Saved</Badge>
            )}
            <Button variant="secondary" size="sm" onClick={handleExportMarkdown}>
              <Download size={12} />
              <span>Export .md</span>
            </Button>
            <Button variant="primary" size="sm" onClick={() => handleSave(false)} disabled={saving}>
              <Save size={12} />
              <span>{saving ? 'Saving...' : 'Save'}</span>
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
      {statusMessage && (
        <div className="ds-empty-state" style={{ textAlign: 'left', padding: '8px 12px' }}>
          {statusMessage}
        </div>
      )}

      <Card
        title="Markdown Editor & Live Sanitized Preview"
        subtitle="GitHub-Flavored Markdown with HTML script/XSS sanitization."
        action={
          <div className="ds-quality-toolbar">
            <select
              aria-label="Editor project"
              className="ds-input"
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <input
              type="text"
              aria-label="Target file path"
              className="ds-input mono"
              placeholder="e.g. docs/GUIDE.md"
              value={filePath}
              onChange={(e) => setFilePath(e.target.value)}
            />
            <Button variant="secondary" size="sm" onClick={() => handleLoadFile(false)}>Load</Button>
            <button type="button" className={`ds-quality-tab ${viewMode === 'edit' ? 'is-active' : ''}`} onClick={() => setViewMode('edit')}>Edit</button>
            <button type="button" className={`ds-quality-tab ${viewMode === 'split' ? 'is-active' : ''}`} onClick={() => setViewMode('split')}>Split</button>
            <button type="button" className={`ds-quality-tab ${viewMode === 'preview' ? 'is-active' : ''}`} onClick={() => setViewMode('preview')}>Preview</button>
          </div>
        }
      >
        {viewMode !== 'preview' && (
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <Button variant="secondary" size="sm" onClick={() => applyFormatSnippet('## Section Heading')}>H2</Button>
            <Button variant="secondary" size="sm" onClick={() => applyFormatSnippet('- [ ] Task item')}>Task List</Button>
            <Button variant="secondary" size="sm" onClick={() => applyFormatSnippet('| Column A | Column B |\n| --- | --- |\n| Value 1 | Value 2 |')}>Table</Button>
            <Button variant="secondary" size="sm" onClick={() => applyFormatSnippet('```bash\necho "example"\n```')}>Code Block</Button>
            <Button variant="secondary" size="sm" onClick={() => applyFormatSnippet('> Note:')}>Quote</Button>
          </div>
        )}

        <div className={viewMode === 'split' ? 'ds-doc-editor-split' : ''}>
          {viewMode !== 'preview' && (
            <textarea
              aria-label="Markdown source"
              className="ds-doc-textarea"
              value={content}
              onChange={(e) => setContent(e.target.value)}
            />
          )}
          {viewMode !== 'edit' && (
            <div>
              <div
                aria-label="Markdown sanitized preview"
                className="ds-md-preview"
                dangerouslySetInnerHTML={{ __html: previewHtml }}
              />
              {blockedNotes.length > 0 && (
                <div style={{ marginTop: 8, fontSize: '12px', color: 'var(--text-muted)' }}>
                  Security filter: {blockedNotes.join(' | ')}
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      <ConfirmDialog
        open={confirmOverwrite}
        title="Confirm File Overwrite"
        message={`File '${filePath}' already exists in the selected project. Overwrite it with current editor contents?`}
        confirmLabel="Overwrite File"
        busy={saving}
        onConfirm={() => handleSave(true)}
        onCancel={() => setConfirmOverwrite(false)}
      />

      <ConfirmDialog
        open={Boolean(pendingLoad)}
        title="Discard Unsaved Changes?"
        message="You have unsaved edits in the Markdown editor. Loading another file will discard those changes."
        confirmLabel="Discard and Load"
        onConfirm={() => handleLoadFile(true)}
        onCancel={() => setPendingLoad(null)}
      />
    </div>
  );
}
