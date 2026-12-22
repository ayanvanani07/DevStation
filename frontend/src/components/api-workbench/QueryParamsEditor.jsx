import { Plus, Trash2 } from 'lucide-react';
import { Button } from '../ui/Button';
import './QueryParamsEditor.css';

export function QueryParamsEditor({ items, onChange, keyPlaceholder = 'param', valuePlaceholder = 'value', addLabel = 'Add Parameter' }) {
  const handleUpdate = (idx, patch) => {
    const next = items.map((item, i) => (i === idx ? { ...item, ...patch } : item));
    onChange(next);
  };

  const handleAdd = () => {
    onChange([...items, { key: '', value: '', enabled: true }]);
  };

  const handleRemove = (idx) => {
    onChange(items.filter((_, i) => i !== idx));
  };

  return (
    <div className="ds-kv-editor">
      {items.length === 0 ? (
        <div className="ds-kv-editor__empty">No entries configured.</div>
      ) : (
        <div className="ds-kv-editor__rows">
          {items.map((item, idx) => (
            <div key={idx} className="ds-kv-editor__row">
              <input
                type="checkbox"
                checked={item.enabled !== false}
                onChange={(e) => handleUpdate(idx, { enabled: e.target.checked })}
                aria-label={`Enable row ${idx + 1}`}
              />
              <input
                type="text"
                className="ds-input mono"
                value={item.key}
                onChange={(e) => handleUpdate(idx, { key: e.target.value })}
                placeholder={keyPlaceholder}
                aria-label={`${keyPlaceholder} key ${idx + 1}`}
              />
              <input
                type="text"
                className="ds-input mono"
                value={item.value}
                onChange={(e) => handleUpdate(idx, { value: e.target.value })}
                placeholder={valuePlaceholder}
                aria-label={`${keyPlaceholder} value ${idx + 1}`}
              />
              <Button
                variant="ghost"
                size="sm"
                onClick={() => handleRemove(idx)}
                aria-label={`Delete row ${idx + 1}`}
              >
                <Trash2 size={13} />
              </Button>
            </div>
          ))}
        </div>
      )}
      <div>
        <Button variant="secondary" size="sm" onClick={handleAdd}>
          <Plus size={13} />
          <span>{addLabel}</span>
        </Button>
      </div>
    </div>
  );
}
