import { AlertTriangle, Eye, Save } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  generateAndSaveDoc,
  listDocTemplates,
  previewGeneratedDoc,
} from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

const DEFAULT_FILENAMES = {
  readme: 'README.md',
  contributing: 'CONTRIBUTING.md',
  changelog: 'CHANGELOG.md',
  api_docs: 'API_DOCUMENTATION.md',
  installation: 'INSTALLATION.md',
  env_config: 'ENVIRONMENT_CONFIG.md',
  dev_setup: 'DEVELOPMENT_SETUP.md',
  architecture: 'ARCHITECTURE.md',
  deployment: 'DEPLOYMENT.md',
};

export function DocumentationGeneratorPage() {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [templates, setTemplates] = useState([]);
  const [templateType, setTemplateType] = useState('readme');
  const [destinationPath, setDestinationPath] = useState('README.md');
  const [fields, setFields] = useState({
    description: '',
    technologies: '',
    install_command: '',
    dev_command: '',
    configuration: '',
    usage: '',
    api_info: '',
    license: 'MIT',
  });
  const [draftMarkdown, setDraftMarkdown] = useState('');
  const [previewHtml, setPreviewHtml] = useState('');
  const [missingFields, setMissingFields] = useState([]);
  const [confirmOverwrite, setConfirmOverwrite] = useState(false);
  const [savedNotice, setSavedNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.get('/projects'), listDocTemplates()])
      .then(([projRes, tplRes]) => {
        if (!active) return;
        const plist = projRes.data?.projects || projRes.data || [];
        const safeP = Array.isArray(plist) ? plist : [];
        setProjects(safeP);
        if (safeP.length > 0) setProjectId(String(safeP[0].id));
        setTemplates(Array.isArray(tplRes) ? tplRes : []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load templates.');
      });
    return () => {
      active = false;
    };
  }, []);

  const handleTemplateChange = (nextType) => {
    setTemplateType(nextType);
    if (DEFAULT_FILENAMES[nextType]) {
      setDestinationPath(DEFAULT_FILENAMES[nextType]);
    }
    setDraftMarkdown('');
    setSavedNotice(null);
  };

  const handlePreview = async () => {
    if (!projectId) return;
    setBusy(true);
    setError(null);
    setSavedNotice(null);
    try {
      const res = await previewGeneratedDoc({
        project_id: Number(projectId),
        template_type: templateType,
        destination_path: destinationPath.trim() || 'README.md',
        confirm_overwrite: false,
        fields,
      });
      setDraftMarkdown(res.generated_markdown);
      setPreviewHtml(res.sanitized_html);
      setMissingFields(res.missing_fields || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Preview generation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async (overwrite = false) => {
    if (!projectId || !destinationPath.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const payloadFields = draftMarkdown.trim() ? { ...fields, custom_content: draftMarkdown } : fields;
      const res = await generateAndSaveDoc({
        project_id: Number(projectId),
        template_type: templateType,
        destination_path: destinationPath.trim(),
        confirm_overwrite: overwrite,
        fields: payloadFields,
      });
      setConfirmOverwrite(false);
      setSavedNotice(`Saved ${res.destination_path} cleanly.`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Save failed.';
      if (msg.toLowerCase().includes('already exists') || msg.toLowerCase().includes('confirm_overwrite')) {
        setConfirmOverwrite(true);
      } else {
        setError(msg);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <div className="ds-quality-toolbar">
            <Button variant="secondary" size="sm" onClick={handlePreview} disabled={!projectId || busy}>
              <Eye size={13} />
              <span>Preview Draft</span>
            </Button>
            <Button variant="primary" size="sm" onClick={() => handleSave(false)} disabled={!projectId || busy}>
              <Save size={13} />
              <span>Save Documentation</span>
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
      {savedNotice && (
        <div className="ds-empty-state" style={{ textAlign: 'left', padding: '8px 12px' }}>
          {savedNotice}
        </div>
      )}

      <Card
        title="Documentation Template Generator (Offline)"
        subtitle="Generates editable documentation drafts using detected project metadata and explicit user inputs."
      >
        <div className="ds-quality-toolbar" style={{ marginBottom: 12 }}>
          <select
            aria-label="Generator project"
            className="ds-input"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <select
            aria-label="Documentation template"
            className="ds-input"
            value={templateType}
            onChange={(e) => handleTemplateChange(e.target.value)}
          >
            {templates.map((t) => (
              <option key={t.template_type} value={t.template_type}>{t.name}</option>
            ))}
          </select>
          <input
            type="text"
            aria-label="Destination path"
            className="ds-input mono"
            placeholder="Destination file path"
            value={destinationPath}
            onChange={(e) => setDestinationPath(e.target.value)}
          />
        </div>

        <div className="ds-quality-grid-2" style={{ marginBottom: 12 }}>
          <input
            type="text"
            className="ds-input"
            placeholder="Project description"
            value={fields.description}
            onChange={(e) => setFields((f) => ({ ...f, description: e.target.value }))}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Technologies override (optional)"
            value={fields.technologies}
            onChange={(e) => setFields((f) => ({ ...f, technologies: e.target.value }))}
          />
          <input
            type="text"
            className="ds-input mono"
            placeholder="Install command (e.g. npm install)"
            value={fields.install_command}
            onChange={(e) => setFields((f) => ({ ...f, install_command: e.target.value }))}
          />
          <input
            type="text"
            className="ds-input mono"
            placeholder="Development command (e.g. npm run dev)"
            value={fields.dev_command}
            onChange={(e) => setFields((f) => ({ ...f, dev_command: e.target.value }))}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Configuration instructions"
            value={fields.configuration}
            onChange={(e) => setFields((f) => ({ ...f, configuration: e.target.value }))}
          />
          <input
            type="text"
            className="ds-input"
            placeholder="Usage instructions"
            value={fields.usage}
            onChange={(e) => setFields((f) => ({ ...f, usage: e.target.value }))}
          />
        </div>

        {missingFields.length > 0 && (
          <div style={{ marginBottom: 10, fontSize: '12px', color: 'var(--text-secondary)' }}>
            Fields needing manual input (<Badge variant="warning">{missingFields.length}</Badge>):{' '}
            <span className="mono">{missingFields.join(', ')}</span>
          </div>
        )}

        <div className="ds-doc-editor-split">
          <textarea
            aria-label="Editable generated markdown"
            className="ds-doc-textarea"
            value={draftMarkdown}
            onChange={(e) => setDraftMarkdown(e.target.value)}
            placeholder="Click Preview Draft to generate an editable Markdown template..."
          />
          <div
            aria-label="Generated markdown preview"
            className="ds-md-preview"
            dangerouslySetInnerHTML={{ __html: previewHtml || '<p>Preview appears here.</p>' }}
          />
        </div>
      </Card>

      <ConfirmDialog
        open={confirmOverwrite}
        title="Overwrite Existing Documentation?"
        message={`File '${destinationPath}' already exists in this project. Confirm to overwrite it with your generated documentation.`}
        confirmLabel="Confirm Overwrite"
        busy={busy}
        onConfirm={() => handleSave(true)}
        onCancel={() => setConfirmOverwrite(false)}
      />
    </div>
  );
}
