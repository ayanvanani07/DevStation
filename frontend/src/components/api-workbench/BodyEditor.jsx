import { Check, Copy, FilePlus, FileText, Plus, Sparkles, Trash2, AlertTriangle } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../ui/Button';
import { QueryParamsEditor } from './QueryParamsEditor';
import './BodyEditor.css';

const BODY_TYPES = [
  { id: 'none', label: 'None' },
  { id: 'json', label: 'JSON' },
  { id: 'raw', label: 'Raw Text' },
  { id: 'form_urlencoded', label: 'Form URL-Encoded' },
  { id: 'multipart', label: 'Multipart Form' },
];

export function BodyEditor({ body, onChange }) {
  const [jsonError, setJsonError] = useState(null);
  const [copied, setCopied] = useState(false);

  const currentType = body.type || 'none';
  const updateBody = (patch) => {
    onChange({ ...body, ...patch });
  };

  const handleFormatJson = () => {
    setJsonError(null);
    if (!body.text?.trim()) return;
    try {
      const parsed = JSON.parse(body.text);
      updateBody({ text: JSON.stringify(parsed, null, 2) });
    } catch (err) {
      setJsonError(err instanceof Error ? err.message : 'Invalid JSON');
    }
  };

  const handleCopyJson = async () => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(body.text || '');
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }
    } catch {
      // Ignore clipboard failure in headless test environments.
    }
  };

  const handleAddMultipartText = () => {
    const next = [
      ...(body.multipart_fields || []),
      { key: '', value: '', field_type: 'text', file_path: null, enabled: true },
    ];
    updateBody({ multipart_fields: next });
  };

  const handleAttachFiles = async () => {
    if (!window.devstationDesktop?.selectFiles) {
      setJsonError('Native file picker is only available inside Electron Desktop.');
      return;
    }
    const res = await window.devstationDesktop.selectFiles();
    if (!res.canceled && res.paths?.length) {
      const added = res.paths.map((filePath) => ({
        key: 'file',
        value: filePath.split(/[\\/]/).pop() || 'file',
        field_type: 'file',
        file_path: filePath,
        enabled: true,
      }));
      updateBody({
        multipart_fields: [...(body.multipart_fields || []), ...added],
      });
    }
  };

  const updateMultipartRow = (idx, patch) => {
    const next = (body.multipart_fields || []).map((f, i) =>
      i === idx ? { ...f, ...patch } : f
    );
    updateBody({ multipart_fields: next });
  };

  const removeMultipartRow = (idx) => {
    updateBody({
      multipart_fields: (body.multipart_fields || []).filter((_, i) => i !== idx),
    });
  };

  const rawText = body.text || '';
  const lineCount = rawText ? rawText.split('\n').length : 0;
  const charCount = rawText.length;

  return (
    <div className="ds-body-editor">
      <div className="ds-body-segmented" role="radiogroup" aria-label="Request body type">
        {BODY_TYPES.map((t) => {
          const active = currentType === t.id;
          return (
            <button
              key={t.id}
              type="button"
              role="radio"
              aria-checked={active}
              className={`ds-body-segmented__btn ${active ? 'is-active' : ''}`}
              onClick={() => {
                setJsonError(null);
                updateBody({ type: t.id });
              }}
            >
              {t.label}
            </button>
          );
        })}
      </div>

      {currentType === 'none' && (
        <div className="ds-body-empty">
          <FileText size={17} />
          <span>This request will be sent without a body.</span>
        </div>
      )}

      {(currentType === 'json' || currentType === 'raw') && (
        <div className="ds-body-card">
          <div className="ds-body-card__toolbar">
            <div className="ds-table__actions">
              {currentType === 'json' && (
                <Button variant="secondary" size="sm" onClick={handleFormatJson}>
                  <Sparkles size={12} />
                  <span>Format &amp; Validate JSON</span>
                </Button>
              )}
              <Button variant="ghost" size="sm" onClick={handleCopyJson}>
                {copied ? <Check size={12} /> : <Copy size={12} />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </Button>
            </div>
            <span className="ds-body-card__metrics mono">
              {lineCount} {lineCount === 1 ? 'line' : 'lines'} · {charCount} chars
            </span>
          </div>

          {jsonError && (
            <div className="ds-body-card__alert mono" role="alert">
              <AlertTriangle size={13} />
              <span>{jsonError}</span>
            </div>
          )}

          <textarea
            className="ds-body-card__textarea mono"
            rows={10}
            value={rawText}
            onChange={(e) => {
              setJsonError(null);
              updateBody({ text: e.target.value });
            }}
            placeholder={currentType === 'json' ? '{\n  "key": "value"\n}' : 'Raw request payload'}
            aria-label="Request body text"
          />
        </div>
      )}

      {currentType === 'form_urlencoded' && (
        <QueryParamsEditor
          items={body.form_fields || []}
          onChange={(next) => updateBody({ form_fields: next })}
          keyPlaceholder="field"
          valuePlaceholder="value"
          addLabel="Add Form Field"
        />
      )}

      {currentType === 'multipart' && (
        <div className="ds-kv-editor">
          {jsonError && (
            <div className="ds-form__error" role="alert">
              {jsonError}
            </div>
          )}
          {(body.multipart_fields || []).length === 0 ? (
            <div className="ds-body-empty">No multipart fields or files attached.</div>
          ) : (
            <div className="ds-body-multipart__rows">
              {(body.multipart_fields || []).map((field, idx) => (
                <div key={idx} className="ds-body-multipart__row">
                  <input
                    type="checkbox"
                    aria-label={`Enable multipart field ${idx + 1}`}
                    checked={field.enabled !== false}
                    onChange={(e) => updateMultipartRow(idx, { enabled: e.target.checked })}
                  />
                  <input
                    type="text"
                    className="ds-input mono"
                    value={field.key}
                    onChange={(e) => updateMultipartRow(idx, { key: e.target.value })}
                    placeholder="field_name"
                    aria-label={`Field key ${idx + 1}`}
                  />
                  <span className={`ds-body-multipart__type mono ${field.field_type === 'file' ? 'is-file' : 'is-text'}`}>
                    {field.field_type === 'file' ? 'FILE' : 'TEXT'}
                  </span>
                  {field.field_type === 'file' ? (
                    <input
                      type="text"
                      className="ds-input mono"
                      value={field.file_path || ''}
                      onChange={(e) => updateMultipartRow(idx, { file_path: e.target.value })}
                      placeholder="Path to local file"
                      aria-label={`File path ${idx + 1}`}
                    />
                  ) : (
                    <input
                      type="text"
                      className="ds-input mono"
                      value={field.value || ''}
                      onChange={(e) => updateMultipartRow(idx, { value: e.target.value })}
                      placeholder="field value"
                      aria-label={`Field value ${idx + 1}`}
                    />
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => removeMultipartRow(idx)}
                    aria-label={`Remove multipart row ${idx + 1}`}
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
              ))}
            </div>
          )}
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={handleAddMultipartText}>
              <Plus size={13} />
              <span>Add Text Field</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleAttachFiles}>
              <FilePlus size={13} />
              <span>Attach File(s)</span>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
