import { AlertTriangle, Copy, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { encodeDecodeText } from '../../services/localUtilities';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function EncodingUtilityPage() {
  const [input, setInput] = useState('Hello DevStation!');
  const [output, setOutput] = useState('');
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(null);

  const run = (mode) => {
    setError(null);
    try {
      setOutput(encodeDecodeText(input, mode));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Encoding operation failed.');
      setOutput('');
    }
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
            <Button
              variant="secondary"
              size="sm"
              disabled={!output}
              onClick={async () => {
                await navigator.clipboard.writeText(output);
                setCopied(true);
                window.setTimeout(() => setCopied(false), 1500);
              }}
            >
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

      <Card title="Base64, URL, HTML Entities & Unicode Inspector" subtitle="Local UTF-8 transformations.">
        <div className="ds-quality-toolbar" style={{ marginBottom: 12 }}>
          <Button variant="primary" size="sm" onClick={() => run('b64_encode')}>Base64 Encode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('b64_decode')}>Base64 Decode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('url_encode')}>URL Encode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('url_decode')}>URL Decode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('html_encode')}>HTML Encode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('html_decode')}>HTML Decode</Button>
          <Button variant="secondary" size="sm" onClick={() => run('unicode')}>Unicode Inspector</Button>
        </div>
        <div className="ds-util-io-grid">
          <textarea aria-label="Encoding Input" className="ds-util-textarea" value={input} onChange={(e) => setInput(e.target.value)} />
          <textarea aria-label="Encoding Output" className="ds-util-textarea" value={output} readOnly />
        </div>
      </Card>
    </div>
  );
}
