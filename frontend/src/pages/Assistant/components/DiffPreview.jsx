import { Check, Copy, FileDiff } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

function parseUnifiedDiff(diffText) {
  const raw = String(diffText || '');
  const lines = raw.split(/\r?\n/);
  const hunks = [];
  let current = null;
  let additions = 0;
  let deletions = 0;
  let oldLn = 0;
  let newLn = 0;
  const headers = [];

  lines.forEach((line) => {
    if (line.startsWith('--- ') || line.startsWith('+++ ')) {
      headers.push(line);
      return;
    }
    const hunkHeader = /^@@\s+-(\d+)(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@(.*)$/.exec(line);
    if (hunkHeader) {
      oldLn = Number(hunkHeader[1]);
      newLn = Number(hunkHeader[2]);
      current = {
        index: hunks.length,
        header: line,
        rows: [],
      };
      hunks.push(current);
      return;
    }
    if (!current) {
      current = {
        index: hunks.length,
        header: 'Changes',
        rows: [],
      };
      hunks.push(current);
    }
    if (line.startsWith('+')) {
      additions += 1;
      current.rows.push({ type: 'add', oldNum: '', newNum: newLn++, text: line.slice(1) });
    } else if (line.startsWith('-')) {
      deletions += 1;
      current.rows.push({ type: 'del', oldNum: oldLn++, newNum: '', text: line.slice(1) });
    } else {
      current.rows.push({
        type: 'ctx',
        oldNum: oldLn ? oldLn++ : '',
        newNum: newLn ? newLn++ : '',
        text: line.startsWith(' ') ? line.slice(1) : line,
      });
    }
  });

  return { hunks, additions, deletions, headers };
}

export function DiffPreview({
  diffText,
  title = 'Unified Diff',
  compact = false,
  selectableHunks = false,
  selectedHunks = null,
  onToggleHunk = null,
}) {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, []);

  const parsed = useMemo(() => parseUnifiedDiff(diffText), [diffText]);

  async function handleCopy() {
    try {
      await navigator?.clipboard?.writeText(String(diffText || ''));
      setCopied(true);
      if (timerRef.current) window.clearTimeout(timerRef.current);
      timerRef.current = window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard failures
    }
  }

  return (
    <div className={`ds-ai-diff ${compact ? 'is-compact' : ''}`}>
      <div className="ds-ai-diff__head">
        <span className="ds-ai-diff__title">
          <FileDiff size={13} aria-hidden="true" />
          <span className="mono">{title}</span>
          <span className="ds-ai-diff__stat is-add">+{parsed.additions}</span>
          <span className="ds-ai-diff__stat is-del">-{parsed.deletions}</span>
        </span>
        <button type="button" className="ds-ai-mini-btn" onClick={handleCopy}>
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy diff'}</span>
        </button>
      </div>

      <div className="ds-ai-diff__body" role="region" aria-label={title}>
        {parsed.hunks.map((hunk) => {
          const isChecked =
            !selectableHunks || !selectedHunks || selectedHunks.includes(hunk.index);
          return (
            <div key={hunk.index} className={`ds-ai-diff__hunk ${isChecked ? '' : 'is-unchecked'}`}>
              <div className="ds-ai-diff__hunk-head">
                {selectableHunks && onToggleHunk ? (
                  <label className="ds-ai-diff__hunk-check">
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={() => onToggleHunk(hunk.index)}
                    />
                    <span className="mono">{hunk.header}</span>
                  </label>
                ) : (
                  <span className="mono">{hunk.header}</span>
                )}
              </div>
              {hunk.rows.map((row, idx) => (
                <div key={idx} className={`ds-ai-diff__line is-${row.type}`}>
                  <span className="ds-ai-diff__ln">{row.oldNum}</span>
                  <span className="ds-ai-diff__ln">{row.newNum}</span>
                  <span className="ds-ai-diff__sign">
                    {row.type === 'add' ? '+' : row.type === 'del' ? '-' : ' '}
                  </span>
                  <span className="ds-ai-diff__code">{row.text}</span>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}
