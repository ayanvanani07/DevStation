import { AlertTriangle, Copy, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { runRegexUtility } from '../../services/documentationService';
import {
  convertColorHex,
  convertTimestamp,
  explainCronExpression,
  generateUuidV4,
} from '../../services/localUtilities';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function DeveloperUtilityPage() {
  const [uuids, setUuids] = useState([generateUuidV4()]);

  const [tsInput, setTsInput] = useState('');
  const [tsUnit, setTsUnit] = useState('auto');
  const [tsResult, setTsResult] = useState(null);

  const [regexPattern, setRegexPattern] = useState('\\d+');
  const [regexText, setRegexText] = useState('Build 42 passed 100 tests');
  const [regexFlags, setRegexFlags] = useState('');
  const [regexResult, setRegexResult] = useState(null);

  const [cronInput, setCronInput] = useState('*/15 * * * 1-5');
  const [cronResult, setCronResult] = useState(null);

  const [hexInput, setHexInput] = useState('#18181B');
  const [colorResult, setColorResult] = useState(() => convertColorHex('#18181B'));
  const [error, setError] = useState(null);

  const handleConvertTs = () => {
    setError(null);
    try {
      setTsResult(convertTimestamp(tsInput, tsUnit));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Timestamp conversion failed.');
    }
  };

  const handleTestRegex = async () => {
    setError(null);
    try {
      const res = await runRegexUtility(regexPattern, regexText, regexFlags);
      setRegexResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Regex error.');
    }
  };

  const handleExplainCron = () => {
    setError(null);
    try {
      setCronResult(explainCronExpression(cronInput));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid cron expression.');
    }
  };

  const handleConvertColor = () => {
    setError(null);
    try {
      setColorResult(convertColorHex(hexInput));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid color.');
    }
  };

  return (
    <div className="ds-util-page">
      <UtilitiesNav />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <div className="ds-quality-grid-2">
        <Card title="UUID v4 Generator" subtitle="Generates cryptographically random UUID v4 strings locally.">
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <Button variant="primary" size="sm" onClick={() => setUuids([generateUuidV4(), generateUuidV4(), generateUuidV4()])}>
              <RefreshCw size={12} />
              <span>Generate 3 UUIDs</span>
            </Button>
            <Button variant="secondary" size="sm" onClick={() => navigator.clipboard.writeText(uuids.join('\n'))}>
              <Copy size={12} />
              <span>Copy</span>
            </Button>
          </div>
          <pre className="ds-quality-output">{uuids.join('\n')}</pre>
        </Card>

        <Card title="Unix Timestamp Converter" subtitle="Explicitly separates seconds vs milliseconds.">
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <input
              type="text"
              className="ds-input mono"
              aria-label="Timestamp input"
              placeholder="Unix seconds, ms, or ISO date (blank = now)"
              value={tsInput}
              onChange={(e) => setTsInput(e.target.value)}
            />
            <select aria-label="Timestamp unit" className="ds-input" value={tsUnit} onChange={(e) => setTsUnit(e.target.value)}>
              <option value="auto">Auto detect</option>
              <option value="seconds">Seconds</option>
              <option value="milliseconds">Milliseconds</option>
            </select>
            <Button variant="primary" size="sm" onClick={handleConvertTs}>Convert</Button>
          </div>
          {tsResult && (
            <pre className="ds-quality-output">
              {`Detected: ${tsResult.unitDetected}\nSeconds: ${tsResult.seconds}\nMilliseconds: ${tsResult.milliseconds}\nUTC ISO: ${tsResult.isoUtc}\nLocal: ${tsResult.localString}`}
            </pre>
          )}
        </Card>

        <Card title="Regex Tester" subtitle="Python regular expression matching.">
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <input type="text" aria-label="Regex pattern" className="ds-input mono" value={regexPattern} onChange={(e) => setRegexPattern(e.target.value)} placeholder="Pattern" />
            <input type="text" aria-label="Regex flags" className="ds-input mono" style={{ maxWidth: 80 }} value={regexFlags} onChange={(e) => setRegexFlags(e.target.value)} placeholder="i/m/s" />
            <Button variant="primary" size="sm" onClick={handleTestRegex}>Test Regex</Button>
          </div>
          <textarea aria-label="Regex test text" className="ds-util-textarea" style={{ minHeight: 90, marginBottom: 8 }} value={regexText} onChange={(e) => setRegexText(e.target.value)} />
          {regexResult && <pre className="ds-quality-output">{JSON.stringify(regexResult, null, 2)}</pre>}
        </Card>

        <Card title="Cron Explainer & Color Converter" subtitle="5-field Cron validation & HEX/RGB/HSL conversion.">
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <input type="text" aria-label="Cron expression" className="ds-input mono" value={cronInput} onChange={(e) => setCronInput(e.target.value)} />
            <Button variant="secondary" size="sm" onClick={handleExplainCron}>Explain Cron</Button>
          </div>
          {cronResult && <div style={{ marginBottom: 12, fontSize: '13px' }}>{cronResult.explanation}</div>}

          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <input type="text" aria-label="HEX color" className="ds-input mono" value={hexInput} onChange={(e) => setHexInput(e.target.value)} />
            <Button variant="secondary" size="sm" onClick={handleConvertColor}>Convert Color</Button>
          </div>
          {colorResult && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <div style={{ width: 24, height: 24, borderRadius: 4, background: colorResult.hex, border: '1px solid var(--border-secondary)' }} />
              <span className="mono" style={{ fontSize: '12px' }}>
                {colorResult.hex} • {colorResult.rgb} • {colorResult.hsl}
              </span>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
