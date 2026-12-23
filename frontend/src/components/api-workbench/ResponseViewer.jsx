import { motion } from 'motion/react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  Search,
  Send,
  XCircle,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { MOTION_VARIANTS, ProgressBar, TRANSITIONS, useMotionPreference } from '../../motion';
import { getAgentRootUrl } from '../../services/authSessionStore';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { AssertionResults } from './AssertionResults';
import { ResponseHeaders } from './ResponseHeaders';
import './ResponseViewer.css';

const RESP_TABS = [
  { id: 'pretty', label: 'Pretty' },
  { id: 'raw', label: 'Raw' },
  { id: 'preview', label: 'Preview' },
  { id: 'headers', label: 'Headers' },
  { id: 'cookies', label: 'Cookies' },
];

function JsonCollapsibleNode({ label, value, depth = 0, forceExpanded = null }) {
  const [collapsed, setCollapsed] = useState(depth > 1);
  const isCollapsed = forceExpanded === null ? collapsed : !forceExpanded;
  const isObject = value !== null && typeof value === 'object';

  if (!isObject) {
    const formatted =
      typeof value === 'string'
        ? `"${value}"`
        : value === null
          ? 'null'
          : String(value);
    const valClass =
      typeof value === 'string'
        ? 'ds-json-str'
        : typeof value === 'number'
          ? 'ds-json-num'
          : typeof value === 'boolean'
            ? 'ds-json-bool'
            : 'ds-json-null';

    return (
      <div className="ds-json-line" style={{ paddingLeft: `${depth * 14}px` }}>
        {label !== null && <span className="ds-json-key">&quot;{label}&quot;: </span>}
        <span className={valClass}>{formatted}</span>
      </div>
    );
  }

  const isArr = Array.isArray(value);
  const entries = isArr ? value.map((v, idx) => [idx, v]) : Object.entries(value);
  const openChar = isArr ? '[' : '{';
  const closeChar = isArr ? ']' : '}';

  return (
    <div className="ds-json-node">
      <button
        type="button"
        className="ds-json-toggle"
        style={{ paddingLeft: `${depth * 14}px` }}
        onClick={() => setCollapsed((p) => !p)}
      >
        {isCollapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
        {label !== null && <span className="ds-json-key">&quot;{label}&quot;: </span>}
        <span>
          {openChar}
          {isCollapsed ? ` ... ${entries.length} items ${closeChar}` : ''}
        </span>
      </button>
      {!isCollapsed && (
        <>
          {entries.map(([k, v]) => (
            <JsonCollapsibleNode
              key={String(k)}
              label={isArr ? null : String(k)}
              value={v}
              depth={depth + 1}
              forceExpanded={forceExpanded}
            />
          ))}
          <div className="ds-json-line" style={{ paddingLeft: `${depth * 14}px` }}>
            {closeChar}
          </div>
        </>
      )}
    </div>
  );
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const EXAMPLE_URL = 'https://dummyjson.com/test';
function getLocalHealthUrl() {
  return `${getAgentRootUrl()}/api/v1/health`;
}

export function ResponseViewer({ response, loading, error, onUseExample }) {
  const [tab, setTab] = useState('pretty');
  const [searchTerm, setSearchTerm] = useState('');
  const [copied, setCopied] = useState(false);
  const [treeExpandMode, setTreeExpandMode] = useState(null);
  const { resolve, effectiveReduced } = useMotionPreference();

  const parsedJson = useMemo(() => {
    if (!response?.is_json || !response?.raw_body) return null;
    try {
      return JSON.parse(response.raw_body);
    } catch {
      return null;
    }
  }, [response]);

  const filteredPrettyText = useMemo(() => {
    const text = response?.pretty_body || '';
    const q = searchTerm.trim().toLowerCase();
    if (!q) return text;
    return text
      .split('\n')
      .filter((line) => line.toLowerCase().includes(q))
      .join('\n');
  }, [response, searchTerm]);

  const handleCopy = async () => {
    const payload = response?.pretty_body || response?.raw_body || '';
    if (!payload) return;
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(payload);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }
    } catch {
      // Ignore clipboard unavailability.
    }
  };

  const handleDownloadBinary = () => {
    if (!response?.binary_base64) return;
    const raw = atob(response.binary_base64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) {
      bytes[i] = raw.charCodeAt(i);
    }
    const blob = new Blob([bytes], {
      type: response.content_type || 'application/octet-stream',
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'response.bin';
    anchor.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="ds-resp-empty ds-resp-empty--center" role="status" aria-live="polite">
        <div style={{ width: '180px' }}>
          <ProgressBar value={null} label="Sending request" />
        </div>
        <strong>Sending request...</strong>
        <span>Waiting for the server to respond.</span>
      </div>
    );
  }

  if (error) {
    return (
      <motion.div
        className="ds-resp-error"
        role="alert"
        variants={resolve(MOTION_VARIANTS.fadeUp)}
        initial="initial"
        animate="animate"
      >
        <XCircle size={20} />
        <div>
          <strong>Request failed</strong>
          <p>{error}</p>
          <span className="ds-resp-hint">
            Check the URL, your network connection, and the Settings tab (timeout / TLS).
          </span>
        </div>
      </motion.div>
    );
  }

  if (!response) {
    return (
      <div className="ds-resp-empty ds-resp-empty--center">
        <div className="ds-resp-empty__icon">
          <Send size={18} />
        </div>
        <strong>No response yet</strong>
        <span>
          Enter a URL above and press <kbd className="ds-kbd">Send</kbd> or{' '}
          <kbd className="ds-kbd">Ctrl+Enter</kbd>. The real HTTP response appears here.
        </span>
        {onUseExample && (
          <div className="ds-resp-empty__examples">
            <Button variant="secondary" size="sm" onClick={() => onUseExample(EXAMPLE_URL)}>
              Try {EXAMPLE_URL}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => onUseExample(getLocalHealthUrl())}>
              Try Local Agent Health
            </Button>
          </div>
        )}
      </div>
    );
  }

  const okStatus = response.status_code >= 200 && response.status_code < 400;
  const StatusIcon = okStatus ? CheckCircle2 : AlertTriangle;
  const durationLabel =
    response.duration_ms >= 1000
      ? `${(response.duration_ms / 1000).toFixed(2)} s`
      : `${response.duration_ms} ms`;

  return (
    <motion.div
      className="ds-resp-viewer"
      variants={resolve(MOTION_VARIANTS.fadeUp)}
      initial="initial"
      animate="animate"
    >
      <div className="ds-resp-meta">
        <div className="ds-resp-meta__left">
          <span className={`ds-resp-status ${okStatus ? 'is-ok' : 'is-bad'}`}>
            <StatusIcon size={13} />
            <span className="mono">
              {response.status_code} {response.status_text}
            </span>
          </span>
          <span className="ds-resp-chip" title="Response time">
            <span className="ds-resp-chip__label">Time</span>
            <span className="mono">{durationLabel}</span>
          </span>
          <span className="ds-resp-chip" title="Response size">
            <span className="ds-resp-chip__label">Size</span>
            <span className="mono">{formatSize(response.size_bytes)}</span>
          </span>
          {response.content_type && (
            <Badge variant="muted">{response.content_type.split(';')[0]}</Badge>
          )}
          {response.assertions && response.assertions.total > 0 && (
            <Badge
              variant={
                response.assertions.passed === response.assertions.total ? 'active' : 'warning'
              }
            >
              Tests {response.assertions.passed}/{response.assertions.total}
            </Badge>
          )}
        </div>

        <div className="ds-table__actions">
          {tab === 'pretty' && parsedJson && !searchTerm.trim() && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setTreeExpandMode((p) => (p === true ? false : true))}
            >
              {treeExpandMode === true ? 'Collapse Tree' : 'Expand All'}
            </Button>
          )}
          {!response.is_binary && (
            <Button variant="ghost" size="sm" onClick={handleCopy}>
              {copied ? <Check size={12} /> : <Copy size={12} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </Button>
          )}
          {response.is_binary && response.binary_base64 && (
            <Button variant="secondary" size="sm" onClick={handleDownloadBinary}>
              <Download size={12} />
              <span>Download</span>
            </Button>
          )}
        </div>
      </div>

      <div className="ds-resp-url mono" title={response.final_url}>
        Final URL: {response.final_url}
      </div>

      {response.unresolved_variables?.length > 0 && (
        <div className="ds-diff-notice" role="status">
          Unresolved variables: <span className="mono">{response.unresolved_variables.join(', ')}</span>
        </div>
      )}

      {response.notice && (
        <div className="ds-diff-notice" role="status">
          {response.notice}
        </div>
      )}

      <div className="ds-resp-tabs-bar">
        <nav className="ds-tabs" aria-label="Response sections">
          {RESP_TABS.map((t) => {
            const isActive = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                className={`ds-tab ds-tab--motion ${isActive ? 'is-active' : ''}`}
                onClick={() => setTab(t.id)}
              >
                <span>
                  {t.label}
                  {t.id === 'headers' ? ` (${response.headers?.length || 0})` : ''}
                  {t.id === 'cookies' ? ` (${response.cookies?.length || 0})` : ''}
                </span>
                {isActive && !effectiveReduced && (
                  <motion.span
                    layoutId="resp-viewer-tabs"
                    className="ds-tab__indicator"
                    transition={TRANSITIONS.springSnappy}
                  />
                )}
              </button>
            );
          })}
          {response.assertions && (
            <button
              type="button"
              className={`ds-tab ds-tab--motion ${tab === 'assertions' ? 'is-active' : ''}`}
              onClick={() => setTab('assertions')}
            >
              <span>Assertions ({response.assertions.passed}/{response.assertions.total})</span>
              {tab === 'assertions' && !effectiveReduced && (
                <motion.span
                  layoutId="resp-viewer-tabs"
                  className="ds-tab__indicator"
                  transition={TRANSITIONS.springSnappy}
                />
              )}
            </button>
          )}
        </nav>

        {tab === 'pretty' && !response.is_binary && (
          <div className="ds-resp-search">
            <Search size={12} className="ds-projects__search-icon" />
            <input
              type="search"
              className="ds-input ds-projects__search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter lines..."
              aria-label="Search response body"
            />
          </div>
        )}
      </div>

      <div className="ds-resp-body">
        {tab === 'pretty' && (
          response.is_binary ? (
            <div className="ds-resp-empty">
              Binary payload ({formatSize(response.size_bytes)}, {response.content_type || 'unknown'}).
            </div>
          ) : parsedJson && !searchTerm.trim() ? (
            <div className="ds-json-tree mono">
              <JsonCollapsibleNode label={null} value={parsedJson} depth={0} forceExpanded={treeExpandMode} />
            </div>
          ) : (
            <pre className="ds-resp-pre mono">{filteredPrettyText || '(empty body)'}</pre>
          )
        )}

        {tab === 'raw' && (
          <pre className="ds-resp-pre mono">
            {response.is_binary ? '[Binary response omitted]' : response.raw_body || '(empty body)'}
          </pre>
        )}

        {tab === 'preview' && (
          response.is_binary ? (
            <div className="ds-resp-empty">
              Binary preview is unavailable. Use Download to save the payload.
            </div>
          ) : response.is_html ? (
            <div className="ds-resp-preview-box">
              <p className="ds-muted-text">
                Untrusted HTML responses are never rendered as active DOM. Escaped source preview:
              </p>
              <pre className="ds-resp-pre mono">{response.raw_body}</pre>
            </div>
          ) : (
            <pre className="ds-resp-pre mono">{response.pretty_body || '(empty body)'}</pre>
          )
        )}

        {tab === 'headers' && <ResponseHeaders headers={response.headers || []} />}

        {tab === 'cookies' && (
          (response.cookies || []).length === 0 ? (
            <div className="ds-kv-editor__empty">No cookies set in this response.</div>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Value</th>
                    <th>Domain</th>
                    <th>Path</th>
                  </tr>
                </thead>
                <tbody>
                  {response.cookies.map((c, i) => (
                    <tr key={`${c.name}-${i}`}>
                      <td className="mono">{c.name}</td>
                      <td className="mono">{c.value}</td>
                      <td className="mono">{c.domain}</td>
                      <td className="mono">{c.path}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {tab === 'assertions' && response.assertions && (
          <AssertionResults
            assertions={[]}
            onChange={() => {}}
            resultsSummary={response.assertions}
          />
        )}
      </div>
    </motion.div>
  );
}
