import { Copy } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './CommitList.css';

export function CommitList({ commits, selectedHash, onSelectCommit, onCopyHash }) {
  if (!commits || commits.length === 0) {
    return <div className="ds-diff-empty">No commits found in this repository.</div>;
  }

  return (
    <ul className="ds-commit-list">
      {commits.map((commit) => {
        const active = selectedHash === commit.hash;
        return (
          <li key={commit.hash} className={`ds-commit-item ${active ? 'is-selected' : ''}`}>
            <button
              type="button"
              className="ds-commit-item__btn"
              onClick={() => onSelectCommit(commit)}
            >
              <div className="ds-commit-item__top">
                <span className="mono ds-commit-item__hash">{commit.short_hash}</span>
                <span className="ds-commit-item__msg">{commit.message}</span>
                {commit.refs && <Badge variant="muted">{commit.refs}</Badge>}
              </div>
              <div className="ds-commit-item__meta mono">
                <span>{commit.author}</span>
                <span>{new Date(commit.date).toLocaleString()}</span>
              </div>
            </button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onCopyHash(commit.hash)}
              title="Copy full commit hash"
              aria-label={`Copy hash ${commit.short_hash}`}
            >
              <Copy size={13} />
            </Button>
          </li>
        );
      })}
    </ul>
  );
}
