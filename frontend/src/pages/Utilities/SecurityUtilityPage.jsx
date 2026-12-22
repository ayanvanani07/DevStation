import { AlertTriangle, Copy, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { runHashUtility, runJwtDecodeUtility } from '../../services/documentationService';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

export function SecurityUtilityPage() {
  const [hashInput, setHashInput] = useState('devstation');
  const [algorithm, setAlgorithm] = useState('sha256');
  const [hashResult, setHashResult] = useState('');

  const [jwtToken, setJwtToken] = useState('');
  const [jwtResult, setJwtResult] = useState(null);
  const [error, setError] = useState(null);

  const handleHash = async () => {
    setError(null);
    try {
      const res = await runHashUtility(hashInput, algorithm);
      setHashResult(res.digest);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Hash generation failed.');
    }
  };

  const handleJwt = async () => {
    setError(null);
    try {
      const res = await runJwtDecodeUtility(jwtToken);
      setJwtResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'JWT decode failed.');
      setJwtResult(null);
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
        <Card title="Cryptographic Hash Generator" subtitle="Local MD5, SHA-1, SHA-256, and SHA-512 computation.">
          <textarea
            aria-label="Hash Input"
            className="ds-util-textarea"
            style={{ minHeight: 120, marginBottom: 10 }}
            value={hashInput}
            onChange={(e) => setHashInput(e.target.value)}
          />
          <div className="ds-quality-toolbar" style={{ marginBottom: 10 }}>
            <select aria-label="Hash algorithm" className="ds-input" value={algorithm} onChange={(e) => setAlgorithm(e.target.value)}>
              <option value="sha256">SHA-256</option>
              <option value="sha512">SHA-512</option>
              <option value="sha1">SHA-1</option>
              <option value="md5">MD5</option>
            </select>
            <Button variant="primary" size="sm" onClick={handleHash}>Generate Hash</Button>
            {hashResult && (
              <Button variant="secondary" size="sm" onClick={() => navigator.clipboard.writeText(hashResult)}>
                <Copy size={12} />
                <span>Copy</span>
              </Button>
            )}
          </div>
          <pre className="ds-quality-output">{hashResult || 'Digest output appears here.'}</pre>
        </Card>

        <Card
          title="JWT Structure Inspector"
          subtitle="Decodes Base64URL header & payload only — does NOT verify cryptographic signatures."
          action={<Badge variant="warning">Unverified Decode Only</Badge>}
        >
          <textarea
            aria-label="JWT Token Input"
            className="ds-util-textarea"
            style={{ minHeight: 120, marginBottom: 10 }}
            placeholder="Paste header.payload.signature JWT..."
            value={jwtToken}
            onChange={(e) => setJwtToken(e.target.value)}
          />
          <Button variant="primary" size="sm" onClick={handleJwt}>Decode JWT Structure</Button>
          {jwtResult && (
            <div style={{ marginTop: 12 }}>
              <div className="ds-form__error" style={{ marginBottom: 8 }}>
                <ShieldAlert size={14} />
                <span>{jwtResult.security_notice}</span>
              </div>
              <pre className="ds-quality-output">
                {JSON.stringify({ header: jwtResult.header, payload: jwtResult.payload }, null, 2)}
              </pre>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
