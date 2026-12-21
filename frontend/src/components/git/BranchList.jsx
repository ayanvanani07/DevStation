import { Check, Pencil, Trash2 } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './BranchList.css';

export function BranchList({
  branches,
  onCheckout,
  onRename,
  onDelete,
}) {
  const local = branches.filter((b) => !b.is_remote);
  const remote = branches.filter((b) => b.is_remote);

  return (
    <div className="ds-branch-lists">
      <div>
        <div className="ds-section-heading">Local Branches ({local.length})</div>
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Branch</th>
                <th>Commit</th>
                <th>Upstream</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {local.map((b) => (
                <tr key={`local-${b.name}`}>
                  <td className="mono">
                    {b.name} {b.is_current && <Badge variant="active">Current</Badge>}
                  </td>
                  <td className="mono">{b.commit_hash || '—'}</td>
                  <td className="mono">{b.upstream || '—'}</td>
                  <td>
                    <div className="ds-table__actions">
                      {!b.is_current && (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => onCheckout(b.name)}
                        >
                          <Check size={12} />
                          <span>Checkout</span>
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => onRename(b)}
                        aria-label={`Rename ${b.name}`}
                      >
                        <Pencil size={13} />
                      </Button>
                      {!b.is_current && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onDelete(b)}
                          aria-label={`Delete ${b.name}`}
                        >
                          <Trash2 size={13} />
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <div className="ds-section-heading">Remote Branches ({remote.length})</div>
        {remote.length === 0 ? (
          <div className="ds-muted-text">No remote tracking branches discovered.</div>
        ) : (
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Remote Branch</th>
                  <th>Commit</th>
                  <th>Latest Subject</th>
                </tr>
              </thead>
              <tbody>
                {remote.map((b) => (
                  <tr key={`remote-${b.name}`}>
                    <td className="mono">
                      {b.name} <Badge variant="muted">Remote</Badge>
                    </td>
                    <td className="mono">{b.commit_hash || '—'}</td>
                    <td className="ds-table__desc">{b.subject || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
