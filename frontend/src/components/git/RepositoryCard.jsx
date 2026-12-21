import { FolderOpen, GitBranch, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './RepositoryCard.css';

export function RepositoryCard({ repository, onOpenFolder, onRefresh }) {
  return (
    <article className="ds-repo-card">
      <div className="ds-repo-card__top">
        <div className="ds-repo-card__title-row">
          <Link to={`/git/${repository.id}`} className="ds-repo-card__title">
            {repository.repository_name}
          </Link>
          {repository.project_name && (
            <Badge variant="muted">{repository.project_name}</Badge>
          )}
        </div>
        {repository.current_branch && (
          <Badge variant="active">
            <GitBranch size={11} />
            <span>{repository.current_branch}</span>
          </Badge>
        )}
      </div>

      <p className="ds-repo-card__path mono" title={repository.repository_path}>
        {repository.repository_path}
      </p>

      <div className="ds-repo-card__commit">
        {repository.latest_commit_hash ? (
          <>
            <span className="mono ds-repo-card__hash">
              {repository.latest_commit_hash.slice(0, 7)}
            </span>
            <span className="ds-repo-card__msg">{repository.latest_commit_message}</span>
          </>
        ) : (
          <span className="ds-muted-text">No commits yet</span>
        )}
      </div>

      <div className="ds-repo-card__footer">
        <span className="ds-repo-card__meta">
          Default: <span className="mono">{repository.default_branch || 'Unknown'}</span>
        </span>
        <div className="ds-repo-card__actions">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onRefresh(repository)}
            title="Refresh repository"
            aria-label={`Refresh ${repository.repository_name}`}
          >
            <RefreshCw size={13} />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onOpenFolder(repository)}
            title="Open repository folder"
            aria-label={`Open folder for ${repository.repository_name}`}
          >
            <FolderOpen size={13} />
          </Button>
          <Link to={`/git/${repository.id}`}>
            <Button variant="secondary" size="sm">
              Open
            </Button>
          </Link>
        </div>
      </div>
    </article>
  );
}
