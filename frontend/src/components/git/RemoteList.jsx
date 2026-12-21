import { Pencil, RefreshCw, Trash2 } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './RemoteList.css';

export function RemoteList({ remotes, onFetchRemote, onEditRemote, onDeleteRemote }) {
  if (!remotes || remotes.length === 0) {
    return <div className="ds-diff-empty">No remotes configured for this repository.</div>;
  }

  return (
    <div className="ds-table-wrap">
      <table className="ds-table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Provider</th>
            <th>Fetch URL</th>
            <th>Push URL</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {remotes.map((remote) => (
            <tr key={remote.name}>
              <td className="mono">{remote.name}</td>
              <td>
                <Badge variant="muted">{remote.provider}</Badge>
              </td>
              <td className="mono">{remote.fetch_url}</td>
              <td className="mono">{remote.push_url}</td>
              <td>
                <div className="ds-table__actions">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onFetchRemote(remote.name)}
                  >
                    <RefreshCw size={12} />
                    <span>Fetch</span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onEditRemote(remote)}
                    aria-label={`Edit remote ${remote.name}`}
                  >
                    <Pencil size={13} />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onDeleteRemote(remote)}
                    aria-label={`Remove remote ${remote.name}`}
                  >
                    <Trash2 size={13} />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
