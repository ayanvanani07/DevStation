import { Check, Copy } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';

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
    });
    lastIndex = fenceRe.lastIndex;
    match = fenceRe.exec(text);
  }
  if (lastIndex < text.length) {
    segments.push({ type: 'text', content: text.slice(lastIndex) });
  }
  return segments;
}

function renderInlineFormatting(line) {
  const parts = line.split(/(`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code key={i} className="ds-ai-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

function CodeBlock({ lang, content }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator?.clipboard?.writeText(content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard failures
    }
  }

  return (
    <div className="ds-ai-codeblock">
      <div className="ds-ai-codeblock__head">
        <span className="mono">{lang || 'code'}</span>
        <Button type="button" variant="ghost" size="sm" onClick={handleCopy}>
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </Button>
      </div>
      <pre className="ds-ai-codeblock__pre">
        <code>{content}</code>
      </pre>
    </div>
  );
}

export function MarkdownMessage({ content }) {
  const segments = parseSegments(content);
  return (
    <div className="ds-ai-md">
      {segments.map((seg, idx) =>
        seg.type === 'code' ? (
          <CodeBlock key={idx} lang={seg.lang} content={seg.content} />
        ) : (
          <div key={idx} className="ds-ai-md__text">
            {seg.content.split(/\r?\n/).map((line, lIdx) => {
              if (line.startsWith('### ')) {
                return <h4 key={lIdx}>{renderInlineFormatting(line.slice(4))}</h4>;
              }
              if (line.startsWith('## ')) {
                return <h3 key={lIdx}>{renderInlineFormatting(line.slice(3))}</h3>;
              }
              if (line.startsWith('# ')) {
                return <h2 key={lIdx}>{renderInlineFormatting(line.slice(2))}</h2>;
              }
              if (!line.trim()) {
                return <div key={lIdx} className="ds-ai-md__gap" />;
              }
              return <p key={lIdx}>{renderInlineFormatting(line)}</p>;
            })}
          </div>
        )
      )}
    </div>
  );
}
