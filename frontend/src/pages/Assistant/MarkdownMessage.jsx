import { Check, Code2, Copy } from 'lucide-react';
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
  const parts = line.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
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
        <span className="ds-ai-codeblock__lang">
          <Code2 size={12} aria-hidden="true" />
          <span>{lang || 'code'}</span>
        </span>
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

function TextSegment({ content }) {
  const lines = content.split(/\r?\n/);
  const blocks = [];
  let listBuffer = [];

  const flushList = (keyPrefix) => {
    if (listBuffer.length > 0) {
      blocks.push(
        <ul key={`${keyPrefix}-ul`} className="ds-ai-md__list">
          {listBuffer.map((item, idx) => (
            <li key={idx}>{renderInlineFormatting(item)}</li>
          ))}
        </ul>
      );
      listBuffer = [];
    }
  };

  lines.forEach((line, lIdx) => {
    const bulletMatch = /^\s*[-*]\s+(.+)$/.exec(line);
    if (bulletMatch) {
      listBuffer.push(bulletMatch[1]);
      return;
    }
    flushList(`l-${lIdx}`);

    if (line.startsWith('### ')) {
      blocks.push(<h4 key={lIdx}>{renderInlineFormatting(line.slice(4))}</h4>);
    } else if (line.startsWith('## ')) {
      blocks.push(<h3 key={lIdx}>{renderInlineFormatting(line.slice(3))}</h3>);
    } else if (line.startsWith('# ')) {
      blocks.push(<h2 key={lIdx}>{renderInlineFormatting(line.slice(2))}</h2>);
    } else if (!line.trim()) {
      blocks.push(<div key={lIdx} className="ds-ai-md__gap" />);
    } else {
      blocks.push(<p key={lIdx}>{renderInlineFormatting(line)}</p>);
    }
  });
  flushList('end');

  return <div className="ds-ai-md__text">{blocks}</div>;
}

export function MarkdownMessage({ content }) {
  const segments = parseSegments(content);
  return (
    <div className="ds-ai-md">
      {segments.map((seg, idx) =>
        seg.type === 'code' ? (
          <CodeBlock key={idx} lang={seg.lang} content={seg.content} />
        ) : (
          <TextSegment key={idx} content={seg.content} />
        )
      )}
    </div>
  );
}
