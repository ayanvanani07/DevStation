import { Plus, Trash2 } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './AssertionResults.css';

const ASSERTION_TYPES = [
  { id: 'status_code', label: 'Status Code Equals', needsTarget: false, placeholder: '200' },
  { id: 'response_time_ms', label: 'Max Response Time (ms)', needsTarget: false, placeholder: '500' },
  { id: 'header_exists', label: 'Header Exists', needsTarget: true, placeholder: 'content-type' },
  { id: 'json_field_exists', label: 'JSON Field Exists', needsTarget: true, placeholder: 'data.id' },
  { id: 'json_field_equals', label: 'JSON Field Equals', needsTarget: true, placeholder: 'healthy' },
  { id: 'json_field_type', label: 'JSON Field Type', needsTarget: true, placeholder: 'string' },
];

export function AssertionResults({ assertions, onChange, resultsSummary }) {
  const handleAdd = () => {
    onChange([
      ...(assertions || []),
      { type: 'status_code', target: '', expected: '200', enabled: true },
    ]);
  };

  const handleUpdate = (idx, patch) => {
    onChange((assertions || []).map((a, i) => (i === idx ? { ...a, ...patch } : a)));
  };

  const handleRemove = (idx) => {
    onChange((assertions || []).filter((_, i) => i !== idx));
  };

  return (
    <div className="ds-assertions">
      <div className="ds-assertions__editor">
        {(assertions || []).length === 0 ? (
          <div className="ds-kv-editor__empty">
            No declarative response assertions configured.
          </div>
        ) : (
          <div className="ds-assertions__rows">
            {(assertions || []).map((rule, idx) => {
              const meta = ASSERTION_TYPES.find((t) => t.id === rule.type) || ASSERTION_TYPES[0];
              return (
                <div key={idx} className="ds-assertions__row">
                  <input
                    type="checkbox"
                    checked={rule.enabled !== false}
                    onChange={(e) => handleUpdate(idx, { enabled: e.target.checked })}
                  />
                  <select
                    className="ds-input"
                    value={rule.type}
                    onChange={(e) => handleUpdate(idx, { type: e.target.value })}
                  >
                    {ASSERTION_TYPES.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    className="ds-input mono"
                    value={rule.target || ''}
                    onChange={(e) => handleUpdate(idx, { target: e.target.value })}
                    placeholder={meta.needsTarget ? 'field / header path' : '—'}
                    disabled={!meta.needsTarget}
                  />
                  <input
                    type="text"
                    className="ds-input mono"
                    value={rule.expected || ''}
                    onChange={(e) => handleUpdate(idx, { expected: e.target.value })}
                    placeholder={meta.placeholder}
                    disabled={rule.type === 'header_exists' || rule.type === 'json_field_exists'}
                  />
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleRemove(idx)}
                    aria-label={`Remove assertion ${idx + 1}`}
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
              );
            })}
          </div>
        )}
        <div>
          <Button variant="secondary" size="sm" onClick={handleAdd}>
            <Plus size={13} />
            <span>Add Assertion</span>
          </Button>
        </div>
      </div>

      {resultsSummary && (
        <div className="ds-assertions__results">
          <div className="ds-assertions__summary">
            <Badge variant={resultsSummary.failed === 0 ? 'active' : 'error'}>
              {resultsSummary.passed} / {resultsSummary.total} Passed
            </Badge>
          </div>
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Result</th>
                  <th>Assertion</th>
                  <th>Expected</th>
                  <th>Actual</th>
                </tr>
              </thead>
              <tbody>
                {resultsSummary.results.map((r, idx) => (
                  <tr key={idx}>
                    <td>
                      <Badge variant={r.passed ? 'active' : 'error'}>
                        {r.passed ? 'PASS' : 'FAIL'}
                      </Badge>
                    </td>
                    <td>{r.message}</td>
                    <td className="mono">{r.expected || '—'}</td>
                    <td className="mono">{r.actual || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
