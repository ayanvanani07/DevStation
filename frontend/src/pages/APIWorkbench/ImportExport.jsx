import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileJson,
  FileUp,
  Upload,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  exportApiCollection,
  fetchApiCollections,
  importApiCollection,
} from '../../services/apiWorkbenchService';
import { ApiWorkbenchNav } from './ApiWorkbenchNav';
import './ImportExport.css';

function getMethodClass(method) {
  const m = (method || '').toUpperCase();
  if (m === 'GET') return 'is-get';
  if (m === 'POST') return 'is-post';
  if (m === 'PUT') return 'is-put';
  if (m === 'PATCH') return 'is-patch';
  if (m === 'DELETE') return 'is-delete';
  return 'is-other';
}

export function ImportExportPage() {
  const [collections, setCollections] = useState([]);
  const [format, setFormat] = useState('auto');
  const [nameOverride, setNameOverride] = useState('');
  const [content, setContent] = useState('');
  const [fileName, setFileName] = useState('');
  const [preview, setPreview] = useState(null);
  const [importBusy, setImportBusy] = useState(false);
  const [error, setError] = useState(null);

  const [exportCollectionId, setExportCollectionId] = useState('');
  const [exportFormat, setExportFormat] = useState('postman_v2_1');
  const [exportedResult, setExportedResult] = useState(null);
  const [exportBusy, setExportBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const loadCollections = useCallback(async () => {
    const items = await fetchApiCollections();
    setCollections(items);
    setExportCollectionId((prev) => prev || (items[0] ? String(items[0].id) : ''));
  }, []);

  useEffect(() => {
    let active = true;
    fetchApiCollections()
      .then((items) => {
        if (!active) return;
        setCollections(items);
        setExportCollectionId((prev) => prev || (items[0] ? String(items[0].id) : ''));
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load collections.');
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setFileName(file.name);
    setContent(text);
    setPreview(null);
    setError(null);
  };

  const handlePreview = async () => {
    if (!content.trim()) {
      setError('Paste or upload a Postman v2.1 or OpenAPI 3.x document first.');
      return;
    }
    setImportBusy(true);
    setError(null);
    try {
      const res = await importApiCollection({
        format,
        content,
        preview_only: true,
        collection_name_override: nameOverride.trim() || null,
      });
      setPreview(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import preview failed.');
    } finally {
      setImportBusy(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!content.trim()) return;
    setImportBusy(true);
    setError(null);
    try {
      const res = await importApiCollection({
        format,
        content,
        preview_only: false,
        collection_name_override: nameOverride.trim() || null,
      });
      setPreview(res);
      await loadCollections();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Collection import failed.');
    } finally {
      setImportBusy(false);
    }
  };

  const handleExport = async () => {
    if (!exportCollectionId) return;
    setExportBusy(true);
    setError(null);
    try {
      const res = await exportApiCollection({
        collection_id: Number(exportCollectionId),
        format: exportFormat,
      });
      setExportedResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Collection export failed.');
    } finally {
      setExportBusy(false);
    }
  };

  const exportedText = exportedResult
    ? typeof exportedResult.content === 'string'
      ? exportedResult.content
      : JSON.stringify(exportedResult.content, null, 2)
    : '';

  const handleDownloadExport = () => {
    if (!exportedResult) return;
    const blob = new Blob([exportedText], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = exportedResult.filename || 'collection.json';
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const handleCopyExport = async () => {
    if (!exportedText) return;
    await navigator.clipboard.writeText(exportedText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="ds-api-import-export">
      <ApiWorkbenchNav />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-api-import-export__grid">
        <Card
          title="Import API Collection"
          subtitle="Supports Postman Collection v2.1 JSON and OpenAPI 3.x JSON/YAML. Imported requests are never executed automatically."
        >
          <div className="ds-form">
            <div className="ds-form__grid">
              <div className="ds-form__field">
                <label htmlFor="import-format">Source Format</label>
                <select
                  id="import-format"
                  className="ds-input"
                  value={format}
                  onChange={(e) => setFormat(e.target.value)}
                >
                  <option value="auto">Auto-detect</option>
                  <option value="postman_v2_1">Postman Collection v2.1</option>
                  <option value="openapi_3">OpenAPI 3.x (JSON / YAML)</option>
                </select>
              </div>
              <div className="ds-form__field">
                <label htmlFor="import-name-override">Collection Name Override</label>
                <input
                  id="import-name-override"
                  type="text"
                  className="ds-input"
                  value={nameOverride}
                  onChange={(e) => setNameOverride(e.target.value)}
                  placeholder="Optional custom name"
                />
              </div>
            </div>

            <div className="ds-form__field">
              <label htmlFor="import-file-input">Upload Specification File</label>
              <div className="ds-import-dropzone">
                <div className="ds-import-dropzone__info">
                  <FileJson size={16} aria-hidden="true" />
                  <span className={fileName ? 'ds-import-dropzone__name mono' : ''}>
                    {fileName || 'Choose a .json, .yaml, or .yml file...'}
                  </span>
                </div>
                <Badge variant="muted">Browse</Badge>
                <input
                  id="import-file-input"
                  type="file"
                  accept=".json,.yaml,.yml"
                  className="ds-import-dropzone__input"
                  onChange={handleFileChange}
                />
              </div>
            </div>

            <div className="ds-form__field">
              <label htmlFor="import-raw-content">Or Paste JSON / YAML Content</label>
              <textarea
                id="import-raw-content"
                className="ds-input mono"
                rows={10}
                value={content}
                onChange={(e) => {
                  setContent(e.target.value);
                  setPreview(null);
                }}
                placeholder='{"info": {"name": "Sample API", "schema": "..."}, "item": []}'
              />
            </div>

            <div className="ds-table__actions">
              <Button variant="secondary" size="sm" onClick={handlePreview} disabled={importBusy}>
                <FileUp size={13} />
                <span>{importBusy ? 'Parsing...' : 'Preview Import'}</span>
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleConfirmImport}
                disabled={importBusy || !content.trim()}
              >
                <Upload size={13} />
                <span>Import Collection</span>
              </Button>
            </div>

            {preview && (
              <div className="ds-import-preview">
                <div className="ds-import-preview__summary">
                  <strong>{preview.collection_name}</strong>
                  <div className="ds-import-preview__meta">
                    <Badge variant="muted">{preview.detected_format}</Badge>
                    <span>
                      {preview.folders_count} folders · {preview.requests_count} requests
                    </span>
                  </div>
                </div>

                {preview.imported_collection_id && (
                  <div className="ds-import-preview__success">
                    <CheckCircle2 size={14} />
                    <span>
                      Imported successfully!{' '}
                      <Link to={`/api-workbench/collections/${preview.imported_collection_id}`}>
                        View Collection
                      </Link>
                    </span>
                  </div>
                )}

                {preview.warnings?.map((msg, i) => (
                  <div key={`iw-${i}`} className="ds-import-preview__warn">
                    <AlertTriangle size={12} />
                    <span>{msg}</span>
                  </div>
                ))}

                {preview.unsupported_features?.length > 0 && (
                  <div className="ds-import-preview__unsupported">
                    <strong>Unsupported features noticed:</strong>{' '}
                    {preview.unsupported_features.join('; ')}
                  </div>
                )}

                {(preview.preview_requests || []).length > 0 && (
                  <div className="ds-table-wrap">
                    <table className="ds-table">
                      <thead>
                        <tr>
                          <th>Method</th>
                          <th>Name</th>
                          <th>Folder</th>
                          <th>URL</th>
                        </tr>
                      </thead>
                      <tbody>
                        {preview.preview_requests.map((r, i) => (
                          <tr key={`pr-${i}`}>
                            <td>
                              <span className={`ds-http-method mono ${getMethodClass(r.method)}`}>
                                {r.method}
                              </span>
                            </td>
                            <td>{r.name}</td>
                            <td>{r.folder_name || '—'}</td>
                            <td className="mono ds-import-preview__url" title={r.url}>
                              {r.url}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
        </Card>

        <Card
          title="Export Collection"
          subtitle="Export saved DevStation collections to Postman Collection v2.1 or OpenAPI 3.0.3 JSON without exposing encrypted vault secrets."
        >
          <div className="ds-form">
            <div className="ds-form__field">
              <label htmlFor="export-collection">Collection</label>
              <select
                id="export-collection"
                className="ds-input"
                value={exportCollectionId}
                onChange={(e) => setExportCollectionId(e.target.value)}
              >
                <option value="">Select a collection...</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.request_count} requests)
                  </option>
                ))}
              </select>
            </div>

            <div className="ds-form__field">
              <label htmlFor="export-format">Export Format</label>
              <select
                id="export-format"
                className="ds-input"
                value={exportFormat}
                onChange={(e) => setExportFormat(e.target.value)}
              >
                <option value="postman_v2_1">Postman Collection v2.1 (JSON)</option>
                <option value="openapi_3">OpenAPI 3.0.3 (JSON)</option>
              </select>
            </div>

            <div>
              <Button
                variant="primary"
                size="sm"
                onClick={handleExport}
                disabled={exportBusy || !exportCollectionId}
              >
                {exportBusy ? 'Generating...' : 'Generate Export'}
              </Button>
            </div>

            {exportedResult && (
              <div className="ds-export-output">
                <div className="ds-export-output__bar">
                  <span className="mono">{exportedResult.filename}</span>
                  <div className="ds-table__actions">
                    <Button variant="secondary" size="sm" onClick={handleCopyExport}>
                      {copied ? <Check size={12} /> : <Copy size={12} />}
                      <span>{copied ? 'Copied' : 'Copy'}</span>
                    </Button>
                    <Button variant="secondary" size="sm" onClick={handleDownloadExport}>
                      <Download size={12} />
                      <span>Download</span>
                    </Button>
                  </div>
                </div>
                <pre className="ds-export-output__pre mono">{exportedText}</pre>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
