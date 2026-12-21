import { Badge } from '../ui/Badge';
import './DiffViewer.css';

export function DiffViewer({ diff, loading = false, emptyMessage = 'Select a file to inspect its diff.' }) {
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
      {diff.notice && (
        <div className="ds-diff-notice" role="status">
          {diff.notice}
        </div>
      )}

      {diff.files.map((file) => (
        <div key={`${file.old_path || ''}-${file.file_path}`} className="ds-diff-file">
          <div className="ds-diff-file__header">
            <span className="mono ds-diff-file__path">{file.file_path}</span>
            <div className="ds-diff-file__stats mono">
              {file.is_binary ? (
                <Badge variant="muted">Binary</Badge>
              ) : (
                <>
                  <span className="ds-diff-stat-add">+{file.additions}</span>
                  <span className="ds-diff-stat-del">-{file.deletions}</span>
                </>
              )}
            </div>
          </div>

          {file.is_binary ? (
            <div className="ds-diff-empty">Binary file diff is omitted.</div>
          ) : (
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
          )}
        </div>
      ))}
    </div>
  );
}
