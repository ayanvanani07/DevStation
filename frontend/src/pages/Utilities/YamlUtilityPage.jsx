import { AlertTriangle, Copy, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { runYamlUtility } from '../../services/documentationService';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function YamlUtilityPage() {
  const [input, setInput] = useState('name: DevStation\nversion: 0.1.0\nlocal: true\n');
  const [output, setOutput] = useState('');
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const execute = async (mode) => {
    setBusy(true);
    setError(null);
    try {
      const res = await runYamlUtility(input, mode);
      setOutput(res.output || '');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'YAML conversion failed.');
      setOutput('');
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async () => {
    if (!output) return;
    await navigator.clipboard.writeText(output);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="ds-util-page">
      <UtilitiesNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={() => { setInput(''); setOutput(''); setError(null); }}>
              <Trash2 size={12} />
              <span>Clear</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={handleCopy} disabled={!output}>
              <Copy size={12} />
              <span>{copied ? 'Copied' : 'Copy Output'}</span>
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

      <Card title="YAML Formatter, Validator & JSON Converter" subtitle="Processed via local DevStation FastAPI PyYAML.">
        <div className="ds-quality-toolbar" style={{ marginBottom: 12 }}>
          <Button variant="primary" size="sm" disabled={busy} onClick={() => execute('format')}>Format YAML</Button>
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => execute('validate')}>Validate YAML</Button>
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => execute('yaml_to_json')}>YAML to JSON</Button>
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => execute('json_to_yaml')}>JSON to YAML</Button>
        </div>
        <div className="ds-util-io-grid">
          <textarea
            aria-label="YAML or JSON Input"
            className="ds-util-textarea"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <textarea
            aria-label="YAML Output"
            className="ds-util-textarea"
            value={output}
            readOnly
          />
        </div>
      </Card>
    </div>
  );
}
