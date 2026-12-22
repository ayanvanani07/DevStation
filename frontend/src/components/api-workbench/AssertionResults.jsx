import { CheckCircle2, Plus, Trash2, XCircle } from 'lucide-react';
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

  const totalCount = resultsSummary?.total || 0;
  const passedCount = resultsSummary?.passed || 0;
  const passPct = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0;
  const allPassed = resultsSummary && resultsSummary.failed === 0;

  return (
    <div className="ds-assertions">
      <div className="ds-assertions__editor">
        {(assertions || []).length === 0 ? (
          <div className="ds-assertions__empty">
            <span>No declarative response assertions configured.</span>
            <Button variant="secondary" size="sm" onClick={handleAdd}>
              <Plus size={13} />
              <span>Add Assertion</span>
            </Button>
          </div>
        ) : (
          <>
            <div className="ds-assertions__col-heads" aria-hidden="true">
              <span />
              <span>Assertion</span>
              <span>Target Path</span>
              <span>Expected</span>
              <span />
            </div>
            <div className="ds-assertions__rows">
              {(assertions || []).map((rule, idx) => {
                const meta = ASSERTION_TYPES.find((t) => t.id === rule.type) || ASSERTION_TYPES[0];
                const disabled = rule.enabled === false;
                return (
                  <div
                    key={idx}
                    className={`ds-assertions__row ${disabled ? 'is-disabled' : ''}`}
                  >
                    <input
                      type="checkbox"
                      aria-label={`Enable assertion ${idx + 1}`}
                      checked={!disabled}
                      onChange={(e) => handleUpdate(idx, { enabled: e.target.checked })}
                    />
                    <select
                      className="ds-input"
                      aria-label={`Assertion type ${idx + 1}`}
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
                      aria-label={`Target path ${idx + 1}`}
                      value={rule.target || ''}
                      onChange={(e) => handleUpdate(idx, { target: e.target.value })}
                      placeholder={meta.needsTarget ? 'field / header path' : '—'}
                      disabled={!meta.needsTarget}
                    />
                    <input
                      type="text"
                      className="ds-input mono"
                      aria-label={`Expected value ${idx + 1}`}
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
            <div>
              <Button variant="secondary" size="sm" onClick={handleAdd}>
                <Plus size={13} />
                <span>Add Assertion</span>
              </Button>
            </div>
          </>
        )}
      </div>

      {resultsSummary && (
        <div className="ds-assertions__results">
          <div className="ds-assertions__summary">
            <Badge variant={allPassed ? 'active' : 'error'}>
              {passedCount} / {totalCount} Passed
            </Badge>
            <div className="ds-assertions__progress-track" role="progressbar" aria-valuenow={passPct} aria-valuemin={0} aria-valuemax={100}>
              <div
                className={`ds-assertions__progress-fill ${allPassed ? 'is-pass' : 'is-fail'}`}
                style={{ width: `${passPct}%` }}
              />
            </div>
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
                        <span className="ds-assertions__badge-inner">
                          {r.passed ? <CheckCircle2 size={11} /> : <XCircle size={11} />}
                          <span>{r.passed ? 'PASS' : 'FAIL'}</span>
                        </span>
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
