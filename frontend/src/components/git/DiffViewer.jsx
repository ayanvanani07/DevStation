import { Columns, Rows } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './DiffViewer.css';

function pairSideBySideLines(lines = []) {
  const rows = [];
  let i = 0;
  while (i < lines.length) {
    const curr = lines[i];
    if (curr.type === 'context') {
      rows.push({ left: curr, right: curr });
      i += 1;
    } else if (curr.type === 'remove') {
      const removed = [];
      const added = [];
      while (i < lines.length && lines[i].type === 'remove') {
        removed.push(lines[i]);
        i += 1;
      }
      while (i < lines.length && lines[i].type === 'add') {
        added.push(lines[i]);
        i += 1;
      }
      const maxLen = Math.max(removed.length, added.length);
      for (let j = 0; j < maxLen; j += 1) {
        rows.push({ left: removed[j] || null, right: added[j] || null });
      }
    } else {
      rows.push({ left: null, right: curr });
      i += 1;
    }
  }
  return rows;
}

export function DiffViewer({ diff, loading = false, emptyMessage = 'Select a file to inspect its diff.' }) {
  const [viewMode, setViewMode] = useState('unified'); // unified | split

  if (loading) {
    return <div className="ds-diff-empty">Loading unified diff...</div>;
  }

  if (!diff) {
    return <div className="ds-diff-empty">{emptyMessage}</div>;
  }

  if ((!diff.files || diff.files.length === 0) && !diff.notice) {
    return <div className="ds-diff-empty">No diff hunks available for this selection.</div>;
  }

  return (
    <div className="ds-diff-viewer">
      <div className="ds-diff-toolbar">
        <span className="ds-muted-text">
          {diff.files?.length || 0} file(s) {diff.truncated ? '· Truncated (large diff)' : ''}
        </span>
        <div className="ds-diff-toolbar__btns">
          <Button
            variant={viewMode === 'unified' ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setViewMode('unified')}
          >
            <Rows size={12} /> Unified
          </Button>
          <Button
            variant={viewMode === 'split' ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setViewMode('split')}
          >
            <Columns size={12} /> Side-by-Side
          </Button>
        </div>
      </div>

      {diff.notice && (
        <div className="ds-diff-notice" role="status">
          {diff.notice}
        </div>
      )}

      {diff.files.map((file) => (
        <div key={`${file.old_path || ''}-${file.file_path}`} className="ds-diff-file">
          <div className="ds-diff-file__header">
            <span className="mono ds-diff-file__path">
              {file.old_path && file.old_path !== file.file_path
                ? `${file.old_path} → ${file.file_path}`
                : file.file_path}
            </span>
            <div className="ds-diff-file__stats mono">
              {file.is_binary ? (
                <Badge variant="muted">Binary</Badge>
              ) : (
                <>
                  {file.old_path && file.old_path !== file.file_path && (
                    <Badge variant="neutral">Renamed</Badge>
                  )}
                  <span className="ds-diff-stat-add">+{file.additions}</span>
                  <span className="ds-diff-stat-del">-{file.deletions}</span>
                </>
              )}
            </div>
          </div>

          {file.is_binary ? (
            <div className="ds-diff-empty">Binary file diff is omitted.</div>
          ) : viewMode === 'unified' ? (
            <div className="ds-diff-hunks mono">
              {file.hunks.map((hunk, hIdx) => (
                <div key={`${hunk.header}-${hIdx}`} className="ds-diff-hunk">
                  <div className="ds-diff-hunk__header">{hunk.header}</div>
                  {hunk.lines.map((line, lIdx) => (
                    <div key={`${hIdx}-${lIdx}`} className={`ds-diff-line ds-diff-line--${line.type}`}>
                      <span className="ds-diff-ln">{line.old_line ?? ''}</span>
                      <span className="ds-diff-ln">{line.new_line ?? ''}</span>
                      <span className="ds-diff-sign">
                        {line.type === 'add' ? '+' : line.type === 'remove' ? '-' : ' '}
                      </span>
                      <span className="ds-diff-code">{line.content}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          ) : (
            <div className="ds-diff-hunks mono">
              {file.hunks.map((hunk, hIdx) => {
                const pairs = pairSideBySideLines(hunk.lines);
                return (
                  <div key={`${hunk.header}-${hIdx}`} className="ds-diff-hunk">
                    <div className="ds-diff-hunk__header">{hunk.header}</div>
                    {pairs.map((pair, pIdx) => (
                      <div key={`${hIdx}-${pIdx}`} className="ds-diff-split-row">
                        <div className={`ds-diff-split-cell ${pair.left ? `ds-diff-line--${pair.left.type}` : 'ds-diff-split-empty'}`}>
                          <span className="ds-diff-ln">{pair.left?.old_line ?? ''}</span>
                          <span className="ds-diff-code">{pair.left?.content ?? ''}</span>
                        </div>
                        <div className={`ds-diff-split-cell ${pair.right ? `ds-diff-line--${pair.right.type}` : 'ds-diff-split-empty'}`}>
                          <span className="ds-diff-ln">{pair.right?.new_line ?? ''}</span>
                          <span className="ds-diff-code">{pair.right?.content ?? ''}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
