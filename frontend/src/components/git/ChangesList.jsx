import { Minus, Plus, RotateCcw } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './ChangesList.css';

export function ChangesList({
  changes,
  selectedFile,
  selectedStaged,
  onSelectFile,
  onStageFile,
  onUnstageFile,
  onDiscardFile,
}) {
  const staged = changes.filter((c) => c.is_staged);
  const unstaged = changes.filter((c) => c.is_unstaged || c.is_untracked || c.is_conflicted);

  return (
    <div className="ds-changes-lists">
      <div className="ds-changes-group">
        <div className="ds-changes-group__title">Staged Changes ({staged.length})</div>
        {staged.length === 0 ? (
          <div className="ds-changes-empty">No staged changes.</div>
        ) : (
          <ul className="ds-changes-items">
            {staged.map((item) => {
              const active = selectedFile === item.path && selectedStaged === true;
              return (
                <li key={`staged-${item.path}`} className={`ds-change-row ${active ? 'is-selected' : ''}`}>
                  <button
                    type="button"
                    className="ds-change-row__btn"
                    onClick={() => onSelectFile(item, true)}
                  >
                    <Badge variant="active">{item.staged_status}</Badge>
                    <span className="mono ds-change-row__path" title={item.path}>
                      {item.path}
                    </span>
                  </button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onUnstageFile(item.path)}
                    title={`Unstage ${item.path}`}
                    aria-label={`Unstage ${item.path}`}
                  >
                    <Minus size={13} />
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="ds-changes-group">
        <div className="ds-changes-group__title">Working Tree Changes ({unstaged.length})</div>
        {unstaged.length === 0 ? (
          <div className="ds-changes-empty">No unstaged or untracked changes.</div>
        ) : (
          <ul className="ds-changes-items">
            {unstaged.map((item) => {
              const active = selectedFile === item.path && selectedStaged === false;
              const code = item.is_conflicted
                ? 'U'
                : item.is_untracked
                  ? '?'
                  : item.unstaged_status;
              return (
                <li key={`unstaged-${item.path}`} className={`ds-change-row ${active ? 'is-selected' : ''}`}>
                  <button
                    type="button"
                    className="ds-change-row__btn"
                    onClick={() => onSelectFile(item, false)}
                  >
                    <Badge variant={item.is_conflicted ? 'error' : 'muted'}>{code}</Badge>
                    <span className="mono ds-change-row__path" title={item.path}>
                      {item.path}
                    </span>
                  </button>
                  <div className="ds-change-row__actions">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onStageFile(item.path)}
                      title={`Stage ${item.path}`}
                      aria-label={`Stage ${item.path}`}
                    >
                      <Plus size={13} />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onDiscardFile(item)}
                      title={`Discard ${item.path}`}
                      aria-label={`Discard ${item.path}`}
                    >
                      <RotateCcw size={13} />
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
