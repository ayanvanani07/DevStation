import { Copy, FilePlus, Plus, Trash2 } from 'lucide-react';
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
  const [copyNotice, setCopyNotice] = useState(null);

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
        setCopyNotice('Copied body');
        setTimeout(() => setCopyNotice(null), 1500);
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

  return (
    <div className="ds-body-editor">
      <div className="ds-body-editor__types" role="radiogroup" aria-label="Request body type">
        {BODY_TYPES.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`ds-tab ${body.type === t.id ? 'is-active' : ''}`}
            onClick={() => {
              setJsonError(null);
              updateBody({ type: t.id });
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {body.type === 'none' && (
        <div className="ds-kv-editor__empty">This request will be sent without a body.</div>
      )}

      {(body.type === 'json' || body.type === 'raw') && (
        <div className="ds-body-editor__text-wrap">
          {body.type === 'json' && (
            <div className="ds-body-editor__toolbar">
              <div className="ds-table__actions">
                <Button variant="secondary" size="sm" onClick={handleFormatJson}>
                  Format & Validate JSON
                </Button>
                <Button variant="ghost" size="sm" onClick={handleCopyJson}>
                  <Copy size={12} />
                  <span>{copyNotice || 'Copy'}</span>
                </Button>
              </div>
              {jsonError && <span className="ds-body-editor__json-err mono">{jsonError}</span>}
            </div>
          )}
          <textarea
            className="ds-input ds-textarea ds-body-editor__textarea mono"
            rows={10}
            value={body.text || ''}
            onChange={(e) => {
              setJsonError(null);
              updateBody({ text: e.target.value });
            }}
            placeholder={body.type === 'json' ? '{\n  "key": "value"\n}' : 'Raw request payload'}
            aria-label="Request body text"
          />
        </div>
      )}

      {body.type === 'form_urlencoded' && (
        <QueryParamsEditor
          items={body.form_fields || []}
          onChange={(next) => updateBody({ form_fields: next })}
          keyPlaceholder="field"
          valuePlaceholder="value"
          addLabel="Add Form Field"
        />
      )}

      {body.type === 'multipart' && (
        <div className="ds-kv-editor">
          {jsonError && (
            <div className="ds-form__error" role="alert">
              {jsonError}
            </div>
          )}
          {(body.multipart_fields || []).length === 0 ? (
            <div className="ds-kv-editor__empty">No multipart fields or files attached.</div>
          ) : (
            <div className="ds-kv-editor__rows">
              {(body.multipart_fields || []).map((field, idx) => (
                <div key={idx} className="ds-kv-editor__row">
                  <input
                    type="checkbox"
                    checked={field.enabled !== false}
                    onChange={(e) => updateMultipartRow(idx, { enabled: e.target.checked })}
                  />
                  <input
                    type="text"
                    className="ds-input mono"
                    value={field.key}
                    onChange={(e) => updateMultipartRow(idx, { key: e.target.value })}
                    placeholder="field_name"
                  />
                  {field.field_type === 'file' ? (
                    <input
                      type="text"
                      className="ds-input mono"
                      value={field.file_path || ''}
                      onChange={(e) => updateMultipartRow(idx, { file_path: e.target.value })}
                      placeholder="Path to local file"
                    />
                  ) : (
                    <input
                      type="text"
                      className="ds-input mono"
                      value={field.value || ''}
                      onChange={(e) => updateMultipartRow(idx, { value: e.target.value })}
                      placeholder="field value"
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
