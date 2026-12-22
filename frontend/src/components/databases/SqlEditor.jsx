import { useMemo, useRef } from 'react';
import './SqlEditor.css';

const SQL_KEYWORDS = new Set([
  'SELECT',
  'FROM',
  'WHERE',
  'JOIN',
  'LEFT',
  'RIGHT',
  'INNER',
  'OUTER',
  'CROSS',
  'ON',
  'AS',
  'AND',
  'OR',
  'NOT',
  'IN',
  'IS',
  'NULL',
  'GROUP',
  'BY',
  'HAVING',
  'ORDER',
  'ASC',
  'DESC',
  'LIMIT',
  'OFFSET',
  'INSERT',
  'INTO',
  'VALUES',
  'UPDATE',
  'SET',
  'DELETE',
  'CREATE',
  'ALTER',
  'DROP',
  'TRUNCATE',
  'TABLE',
  'VIEW',
  'INDEX',
  'PRIMARY',
  'KEY',
  'FOREIGN',
  'REFERENCES',
  'DEFAULT',
  'DISTINCT',
  'UNION',
  'ALL',
  'CASE',
  'WHEN',
  'THEN',
  'ELSE',
  'END',
  'WITH',
  'PRAGMA',
  'EXPLAIN',
  'SHOW',
  'COUNT',
  'SUM',
  'AVG',
  'MIN',
  'MAX',
]);

function tokenizeSqlLine(line) {
  const tokens = [];
  const regex = /(--[^\n]*|'(?:''|[^'])*'|"(?:""|[^"])*"|\b[A-Za-z_][A-Za-z0-9_]*\b|\b\d+(?:\.\d+)?\b|[^\w\s]+|\s+)/g;
  let match = regex.exec(line);
  while (match !== null) {
    const val = match[0];
    let cls = null;
    if (val.startsWith('--')) {
      cls = 'ds-sql-tok--comment';
    } else if (val.startsWith("'") || val.startsWith('"')) {
      cls = 'ds-sql-tok--string';
    } else if (/^\d/.test(val)) {
      cls = 'ds-sql-tok--number';
    } else if (SQL_KEYWORDS.has(val.toUpperCase())) {
      cls = 'ds-sql-tok--keyword';
    }
    tokens.push({ val, cls });
    match = regex.exec(line);
  }
  return tokens;
}

export function SqlEditor({ value, onChange, onExecute, readOnly = false }) {
  const gutterRef = useRef(null);
  const highlightRef = useRef(null);

  const lines = useMemo(() => (value || '').split('\n'), [value]);

  const highlightedLines = useMemo(
    () => lines.map((line) => tokenizeSqlLine(line)),
    [lines]
  );

  const syncScroll = (e) => {
    if (gutterRef.current) {
      gutterRef.current.scrollTop = e.target.scrollTop;
    }
    if (highlightRef.current) {
      highlightRef.current.scrollTop = e.target.scrollTop;
      highlightRef.current.scrollLeft = e.target.scrollLeft;
    }
  };

  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      if (onExecute) onExecute();
      return;
    }
    if (e.key === 'Tab') {
      e.preventDefault();
      const target = e.target;
      const start = target.selectionStart;
      const end = target.selectionEnd;
      const next = `${value.slice(0, start)}  ${value.slice(end)}`;
      onChange(next);
      requestAnimationFrame(() => {
        target.selectionStart = start + 2;
        target.selectionEnd = start + 2;
      });
    }
  };

  return (
    <div className="ds-sql-editor">
      <div className="ds-sql-editor__gutter mono" ref={gutterRef} aria-hidden="true">
        {lines.map((_, idx) => (
          <div key={idx} className="ds-sql-editor__line-num">
            {idx + 1}
          </div>
        ))}
      </div>

      <div className="ds-sql-editor__surface">
        <pre className="ds-sql-editor__highlight mono" ref={highlightRef} aria-hidden="true">
          {highlightedLines.map((toks, idx) => (
            <div key={idx} className="ds-sql-editor__hl-line">
              {toks.length === 0 ? ' ' : null}
              {toks.map((t, j) =>
                t.cls ? (
                  <span key={j} className={t.cls}>
                    {t.val}
                  </span>
                ) : (
                  <span key={j}>{t.val}</span>
                )
              )}
            </div>
          ))}
        </pre>

        <textarea
          className="ds-sql-editor__textarea mono"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onScroll={syncScroll}
          onKeyDown={handleKeyDown}
          readOnly={readOnly}
          spellCheck={false}
          aria-label="SQL Query Editor"
          placeholder="SELECT * FROM sqlite_master WHERE type = 'table' LIMIT 50;"
        />
      </div>
    </div>
  );
}
