import { AlertTriangle, Pencil } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import { listProjectDocFiles, readDocFile } from '../../services/documentationService';
import { DocNav } from './DocNav';
import './Documentation.css';

export function DocumentationViewerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const initialProj = searchParams.get('projectId') || '';
  const initialPath = searchParams.get('path') || '';

  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(initialProj);
  const [files, setFiles] = useState([]);
  const [selectedPath, setSelectedPath] = useState(initialPath);
  const [doc, setDoc] = useState(null);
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
        if (!initialProj && safe.length > 0) setProjectId(String(safe[0].id));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [initialProj]);

  useEffect(() => {
    if (!projectId) return undefined;
    let active = true;
    listProjectDocFiles(Number(projectId))
      .then((disc) => {
        if (!active) return;
        setFiles(disc.files || []);
        if (!selectedPath && disc.files && disc.files.length > 0) {
          setSelectedPath(disc.files[0].file_path);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to list files.');
      });
    return () => {
      active = false;
    };
  }, [projectId, selectedPath]);

  useEffect(() => {
    if (!projectId || !selectedPath) return undefined;
    let active = true;
    readDocFile(Number(projectId), selectedPath)
      .then((res) => {
        if (!active) return;
        setDoc(res);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to read file.');
      });
    return () => {
      active = false;
    };
  }, [projectId, selectedPath]);

  return (
    <div className="ds-doc-page">
      <DocNav
        rightSlot={
          <div className="ds-quality-toolbar">
            <select
              aria-label="Viewer project"
              className="ds-input"
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                setSelectedPath('');
                setSearchParams({ projectId: e.target.value });
              }}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <select
              aria-label="Viewer document"
              className="ds-input"
              value={selectedPath}
              onChange={(e) => {
                setSelectedPath(e.target.value);
                setSearchParams({ projectId, path: e.target.value });
              }}
            >
              {files.map((f) => (
                <option key={f.file_path} value={f.file_path}>{f.file_path}</option>
              ))}
            </select>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {!doc ? (
        <Card title="Document Viewer">
          <div className="ds-empty-state">Select a project documentation file above to view rendered Markdown.</div>
        </Card>
      ) : (
        <Card
          title={doc.file_path}
          subtitle={`${doc.size_bytes} bytes • Modified ${new Date(doc.modified_at).toLocaleString()}`}
          action={
            <Button
              variant="primary"
              size="sm"
              onClick={() =>
                navigate(`/documentation/editor?projectId=${doc.project_id}&path=${encodeURIComponent(doc.file_path)}`)
              }
            >
              <Pencil size={12} />
              <span>Edit Document</span>
            </Button>
          }
        >
          {doc.sanitized_html ? (
            <div className="ds-md-preview" dangerouslySetInnerHTML={{ __html: doc.sanitized_html }} />
          ) : (
            <pre className="ds-quality-output">{doc.content}</pre>
          )}
        </Card>
      )}
    </div>
  );
}
