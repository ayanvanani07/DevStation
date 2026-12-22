import { Copy, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { analyzeAndTransformText } from '../../services/localUtilities';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function TextUtilityPage() {
  const [input, setInput] = useState('alpha beta\ngamma\nalpha beta');
  const [compareInput, setCompareInput] = useState('');
  const [compareMode, setCompareMode] = useState(false);
  const [output, setOutput] = useState('');
  const [copied, setCopied] = useState(false);

  const metrics = analyzeAndTransformText(input, compareInput, 'metrics');

  const runMode = (mode) => {
    setCompareMode(mode === 'compare');
    setOutput(analyzeAndTransformText(input, compareInput, mode).output);
  };

  return (
    <div className="ds-util-page">
      <UtilitiesNav
        rightSlot={
          <div className="ds-table__actions">
            <Button variant="secondary" size="sm" onClick={() => { setInput(''); setCompareInput(''); setOutput(''); }}>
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

      <div className="ds-quality-stats">
        <div className="ds-quality-stat"><span className="ds-quality-stat__label">Lines</span><span className="ds-quality-stat__value">{metrics.lines}</span></div>
        <div className="ds-quality-stat"><span className="ds-quality-stat__label">Words</span><span className="ds-quality-stat__value">{metrics.words}</span></div>
        <div className="ds-quality-stat"><span className="ds-quality-stat__label">Characters</span><span className="ds-quality-stat__value">{metrics.characters}</span></div>
        <div className="ds-quality-stat"><span className="ds-quality-stat__label">Duplicate Lines</span><span className="ds-quality-stat__value">{metrics.duplicateCount}</span></div>
      </div>

      <Card title="Text Comparison, Whitespace, Duplicates & Case" subtitle="Processes input strictly locally.">
        <div className="ds-quality-toolbar" style={{ marginBottom: 12 }}>
          <Button variant="primary" size="sm" onClick={() => runMode('compare')}>Compare Text</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('whitespace')}>Visualize Whitespace</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('duplicates')}>Find Duplicates</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('upper')}>UPPERCASE</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('lower')}>lowercase</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('snake')}>snake_case</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('kebab')}>kebab-case</Button>
          <Button variant="secondary" size="sm" onClick={() => runMode('camel')}>camelCase</Button>
        </div>

        <div className="ds-util-io-grid">
          <div>
            <textarea aria-label="Text Input" className="ds-util-textarea" value={input} onChange={(e) => setInput(e.target.value)} />
            {compareMode && (
              <textarea
                aria-label="Second Text Input"
                className="ds-util-textarea"
                style={{ marginTop: 10, minHeight: 140 }}
                value={compareInput}
                onChange={(e) => setCompareInput(e.target.value)}
                placeholder="Paste second text block to compare..."
              />
            )}
          </div>
          <textarea aria-label="Text Output" className="ds-util-textarea" value={output} readOnly />
        </div>
      </Card>
    </div>
  );
}
