import { AlertTriangle, Copy, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { processJsonTool } from '../../services/localUtilities';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function JsonUtilityPage() {
  const [input, setInput] = useState('{\n  "service": "DevStation",\n  "version": "0.1.0"\n}');
  const [compareInput, setCompareInput] = useState('');
  const [compareMode, setCompareMode] = useState(false);
  const [output, setOutput] = useState('');
  const [treeData, setTreeData] = useState(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(null);

  const runMode = (mode) => {
    setError(null);
    setCompareMode(mode === 'compare');
    try {
      const result = processJsonTool(input, mode, compareInput);
      setOutput(result);
      if (mode === 'tree') {
        setTreeData(JSON.parse(input));
      } else {
        setTreeData(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'JSON operation failed.');
      setOutput('');
      setTreeData(null);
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
            <Button variant="secondary" size="sm" onClick={() => { setInput(''); setCompareInput(''); setOutput(''); setTreeData(null); setError(null); }}>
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

      <Card title="JSON Formatter, Validator, Tree & Diff" subtitle="Runs locally in-browser.">
        <div className="ds-quality-toolbar" style={{ marginBottom: 12 }}>
          <Button variant="primary" size="sm" onClick={() => runMode('format')}>Format</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('validate')}>Validate</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('minify')}>Minify</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('tree')}>Tree View</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('compare')}>Compare JSON</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('escape')}>Escape String</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('unescape')}>Unescape String</Button>
        </div>

        <div className="ds-util-io-grid">
          <div>
            <textarea
              aria-label="JSON Input"
              className="ds-util-textarea"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Paste JSON here..."
            />
            {compareMode && (
              <textarea
                aria-label="Comparison JSON Input"
                className="ds-util-textarea"
                style={{ marginTop: 10, minHeight: 140 }}
                value={compareInput}
                onChange={(e) => setCompareInput(e.target.value)}
                placeholder="Paste second JSON object to compare..."
              />
            )}
          </div>
          <div>
            {treeData !== null ? (
              <pre className="ds-quality-output" aria-label="JSON Tree View" style={{ minHeight: 260 }}>
                {JSON.stringify(treeData, null, 2)}
              </pre>
            ) : (
              <textarea
                aria-label="JSON Output"
                className="ds-util-textarea"
                value={output}
                readOnly
                placeholder="Formatted or validated output appears here..."
              />
            )}
          </div>
        </div>
      </Card>
    </div>
  );
}
