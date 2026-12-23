import { BookmarkPlus, Check, Code2, Copy, FileEdit, Terminal } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { ReasoningBlock } from './components/ReasoningBlock';

const KEYWORDS = new Set([
  'async', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue', 'def', 'default',
  'delete', 'elif', 'else', 'export', 'extends', 'false', 'finally', 'for', 'from', 'function',
  'if', 'import', 'in', 'is', 'let', 'match', 'new', 'None', 'null', 'or', 'and', 'not',
  'pass', 'raise', 'return', 'select', 'static', 'switch', 'throw', 'true', 'True', 'False',
  'try', 'typeof', 'undefined', 'var', 'while', 'with', 'yield', 'FROM', 'SELECT', 'WHERE',
  'INSERT', 'UPDATE', 'DELETE', 'JOIN', 'ORDER', 'GROUP', 'BY', 'AS', 'AND', 'OR',
]);

function highlightCodeLine(line) {
  const tokenRe = /(#.*$|\/\/.*$|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
  const nodes = [];
  let last = 0;
  let m = tokenRe.exec(line);
  while (m !== null) {
    if (m.index > last) nodes.push(line.slice(last, m.index));
    const tok = m[0];
    let cls = null;
    if (tok.startsWith('#') || tok.startsWith('//')) cls = 'ds-tok-cmt';
    else if (tok.startsWith('"') || tok.startsWith("'") || tok.startsWith('`')) cls = 'ds-tok-str';
    else if (/^\d/.test(tok)) cls = 'ds-tok-num';
    else if (KEYWORDS.has(tok)) cls = 'ds-tok-kw';
    nodes.push(cls ? <span key={`${m.index}-${tok}`} className={cls}>{tok}</span> : tok);
    last = tokenRe.lastIndex;
    m = tokenRe.exec(line);
  }
  if (last < line.length) nodes.push(line.slice(last));
  return nodes;
}

function extractThinkAndBody(rawMarkdown, isStreaming = false) {
  const raw = String(rawMarkdown || '');
  const thoughts = [];
  let cleaned = raw.replace(/<think>([\s\S]*?)<\/think>/gi, (_full, inner) => {
    if (inner && inner.trim()) thoughts.push(inner.trim());
    return '';
  });
  let liveThinking = false;
  if (isStreaming) {
    const openIdx = cleaned.search(/<think>/i);
    if (openIdx !== -1) {
      const partialThought = cleaned.slice(openIdx + 7).trim();
      if (partialThought) thoughts.push(partialThought);
      cleaned = cleaned.slice(0, openIdx);
      liveThinking = true;
    }
  }
  return {
    reasoning: thoughts.join('\n\n'),
    body: cleaned.trim(),
    liveThinking,
  };
}

function parseSegments(markdown) {
  const text = String(markdown || '');
  const segments = [];
  const fenceRe = /```([A-Za-z0-9_+-]*)\r?\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match = fenceRe.exec(text);
  while (match !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: 'text', content: text.slice(lastIndex, match.index) });
    }
    segments.push({
      type: 'code',
      lang: match[1] || 'text',
      content: match[2],
      streaming: false,
    });
    lastIndex = fenceRe.lastIndex;
    match = fenceRe.exec(text);
  }
  if (lastIndex < text.length) {
    const tail = text.slice(lastIndex);
    const openFence = /```([A-Za-z0-9_+-]*)\r?\n([\s\S]*)$/.exec(tail);
    if (openFence) {
      const prefix = tail.slice(0, openFence.index);
      if (prefix) {
        segments.push({ type: 'text', content: prefix });
      }
      segments.push({
        type: 'code',
        lang: openFence[1] || 'text',
        content: openFence[2],
        streaming: true,
      });
    } else {
      segments.push({ type: 'text', content: tail });
    }
  }
  return segments;
}

function renderInlineFormatting(line) {
  const parts = line.split(/(\[[^\]]+\]\([^)]+\)|`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    const linkMatch = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(part);
    if (linkMatch) {
      const href = linkMatch[2].trim();
      const safe = /^https?:\/\//i.test(href);
      if (safe) {
        return (
          <a key={i} href={href} target="_blank" rel="noopener noreferrer" className="ds-ai-md__link">
            {linkMatch[1]}
          </a>
        );
      }
      return linkMatch[1];
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code key={i} className="ds-ai-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return part;
  });
}

function CodeBlock({
  lang,
  content,
  streaming = false,
  onApplyCode = null,
  onRunInTerminal = null,
  onSaveSnippet = null,
}) {
  const [copied, setCopied] = useState(false);
  const [saved, setSaved] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, []);

  async function handleCopy() {
    try {
      await navigator?.clipboard?.writeText(content);
      setCopied(true);
      if (timerRef.current) window.clearTimeout(timerRef.current);
      timerRef.current = window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard failures
    }
  }

  const normalizedLang = (lang || 'text').toLowerCase();
  const lines = String(content || '').split(/\r?\n/);
  const isShell = ['bash', 'sh', 'zsh', 'powershell', 'ps1', 'cmd', 'shell'].includes(normalizedLang);

  return (
    <div className={`ds-ai-codeblock ${streaming ? 'is-streaming' : ''}`}>
      <div className="ds-ai-codeblock__head">
        <span className="ds-ai-codeblock__lang">
          <Code2 size={12} aria-hidden="true" />
          <span>{lang || 'code'}</span>
          {normalizedLang === 'mermaid' && <span className="ds-ai-chip">diagram</span>}
          {streaming && <span className="ds-ai-chip is-info">streaming</span>}
        </span>
        <div className="ds-ai-btn-row">
          {onApplyCode && !streaming && normalizedLang !== 'mermaid' && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onApplyCode(content, normalizedLang)}
              title="Open in Assisted File Edit Diff preview"
            >
              <FileEdit size={12} />
              <span>Apply to File</span>
            </Button>
          )}
          {onRunInTerminal && isShell && !streaming && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onRunInTerminal(content, normalizedLang)}
              title="Prepare command in Terminal with confirmation"
            >
              <Terminal size={12} />
              <span>Run in Terminal</span>
            </Button>
          )}
          {onSaveSnippet && !streaming && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={async () => {
                await onSaveSnippet(content, normalizedLang);
                setSaved(true);
                window.setTimeout(() => setSaved(false), 1500);
              }}
              title="Save code block to DevStation Snippets"
            >
              <BookmarkPlus size={12} />
              <span>{saved ? 'Saved' : 'Snippet'}</span>
            </Button>
          )}
          <Button type="button" variant="ghost" size="sm" onClick={handleCopy}>
            {copied ? <Check size={12} /> : <Copy size={12} />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </Button>
        </div>
      </div>
      <pre className="ds-ai-codeblock__pre">
        <code>
          {lines.map((ln, idx) => (
            <div key={idx} className="ds-ai-codeblock__line">
              <span className="ds-ai-codeblock__ln">{idx + 1}</span>
              <span>{highlightCodeLine(ln)}</span>
            </div>
          ))}
        </code>
      </pre>
    </div>
  );
}

function TextSegment({ content }) {
  const lines = content.split(/\r?\n/);
  const blocks = [];
  let listBuffer = [];
  let listOrdered = false;
  let tableBuffer = [];

  const flushList = (keyPrefix) => {
    if (listBuffer.length > 0) {
      const Tag = listOrdered ? 'ol' : 'ul';
      blocks.push(
        <Tag key={`${keyPrefix}-list`} className="ds-ai-md__list">
          {listBuffer.map((item, idx) => (
            <li key={idx}>{renderInlineFormatting(item)}</li>
          ))}
        </Tag>
      );
      listBuffer = [];
    }
  };

  const flushTable = (keyPrefix) => {
    if (tableBuffer.length >= 2) {
      const parseRow = (rowStr) =>
        rowStr
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());
      const headers = parseRow(tableBuffer[0]);
      const dataRows = tableBuffer.slice(2).map(parseRow);
      blocks.push(
        <div key={`${keyPrefix}-tbl`} className="ds-ai-table-scroll">
          <table className="ds-table ds-ai-md__table">
            <thead>
              <tr>
                {headers.map((h, i) => (
                  <th key={i}>{renderInlineFormatting(h)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dataRows.map((cells, rIdx) => (
                <tr key={rIdx}>
                  {headers.map((_, cIdx) => (
                    <td key={cIdx}>{renderInlineFormatting(cells[cIdx] || '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      tableBuffer = [];
    } else if (tableBuffer.length === 1) {
      blocks.push(<p key={`${keyPrefix}-tbl1`}>{renderInlineFormatting(tableBuffer[0])}</p>);
      tableBuffer = [];
    }
  };

  lines.forEach((line, lIdx) => {
    const trimmed = line.trim();
    if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
      flushList(`t-${lIdx}`);
      tableBuffer.push(trimmed);
      return;
    }
    flushTable(`t-${lIdx}`);

    const bulletMatch = /^\s*[-*]\s+(.+)$/.exec(line);
    if (bulletMatch) {
      if (listBuffer.length > 0 && listOrdered) flushList(`lo-${lIdx}`);
      listOrdered = false;
      listBuffer.push(bulletMatch[1]);
      return;
    }
    const numMatch = /^\s*\d+\.\s+(.+)$/.exec(line);
    if (numMatch) {
      if (listBuffer.length > 0 && !listOrdered) flushList(`lu-${lIdx}`);
      listOrdered = true;
      listBuffer.push(numMatch[1]);
      return;
    }
    flushList(`l-${lIdx}`);

    if (line.startsWith('> ')) {
      blocks.push(
        <blockquote key={lIdx} className="ds-ai-md__quote">
          {renderInlineFormatting(line.slice(2))}
        </blockquote>
      );
    } else if (line.startsWith('### ')) {
      blocks.push(<h4 key={lIdx}>{renderInlineFormatting(line.slice(4))}</h4>);
    } else if (line.startsWith('## ')) {
      blocks.push(<h3 key={lIdx}>{renderInlineFormatting(line.slice(3))}</h3>);
    } else if (line.startsWith('# ')) {
      blocks.push(<h2 key={lIdx}>{renderInlineFormatting(line.slice(2))}</h2>);
    } else if (!trimmed) {
      blocks.push(<div key={lIdx} className="ds-ai-md__gap" />);
    } else {
      blocks.push(<p key={lIdx}>{renderInlineFormatting(line)}</p>);
    }
  });
  flushList('end');
  flushTable('end');

  return <div className="ds-ai-md__text">{blocks}</div>;
}

export function MarkdownMessage({
  content,
  reasoning = null,
  streaming = false,
  onApplyCode = null,
  onRunInTerminal = null,
  onSaveSnippet = null,
}) {
  const extracted = extractThinkAndBody(content, streaming);
  const combinedReasoning = reasoning || extracted.reasoning;
  const visibleContent = extracted.body || (!combinedReasoning ? content : '');
  const segments = parseSegments(visibleContent);

  return (
    <div className="ds-ai-md">
      {combinedReasoning && (
        <ReasoningBlock
          reasoning={combinedReasoning}
          streaming={Boolean(streaming && extracted.liveThinking)}
        />
      )}
      {segments.map((seg, idx) =>
        seg.type === 'code' ? (
          <CodeBlock
            key={idx}
            lang={seg.lang}
            content={seg.content}
            streaming={Boolean(seg.streaming)}
            onApplyCode={onApplyCode}
            onRunInTerminal={onRunInTerminal}
            onSaveSnippet={onSaveSnippet}
          />
        ) : (
          <TextSegment key={idx} content={seg.content} />
        )
      )}
    </div>
  );
}
