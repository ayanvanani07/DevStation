import { AlertTriangle, Terminal as TerminalIcon } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '../ui/Badge';
import { Card } from '../ui/Card';

const STATE_LABELS = {
  merge: 'Merge in Progress',
  rebase: 'Rebase in Progress',
  cherry_pick: 'Cherry-Pick in Progress',
  revert: 'Revert in Progress',
};

export function GitConflictPanel({ status, projectId = null }) {
  if (!status) return null;
  const opState = status.operation_state || 'clean';
  const conflictedFiles = (status.changes || []).filter((c) => c.is_conflicted);

  if (opState === 'clean' && !status.has_conflicts) {
    return null;
  }

  return (
    <Card
      title="Merge & Conflict State"
      subtitle="Manual resolution required — DevStation never auto-resolves conflicts or aborts operations silently."
      action={
        <Badge variant="error">{STATE_LABELS[opState] || 'Unresolved Conflicts'}</Badge>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {conflictedFiles.length > 0 && (
          <div>
            <strong>Conflicted Files ({conflictedFiles.length}):</strong>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
              {conflictedFiles.map((f) => (
                <Badge key={f.path} variant="error">
                  <span className="mono">{f.path}</span>
                </Badge>
              ))}
            </div>
          </div>
        )}

        {(status.recovery_hints || []).length > 0 && (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: '#d4d4d8' }}>
            {status.recovery_hints.map((hint) => (
              <li key={hint}>{hint}</li>
            ))}
          </ul>
        )}

        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <AlertTriangle size={14} />
          <span className="ds-muted-text">
            Resolve conflict markers in your code editor, then stage the resolved files or use the repository terminal.
          </span>
          <Link
            to={projectId ? `/terminal?projectId=${projectId}` : '/terminal'}
            className="ds-btn ds-btn--secondary ds-btn--sm"
          >
            <TerminalIcon size={12} /> Open Repository Terminal
          </Link>
        </div>
      </div>
    </Card>
  );
}
