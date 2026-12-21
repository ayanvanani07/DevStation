import { FolderOpen, GitBranch, Star } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './ProjectCard.css';

function formatRelativeDate(value) {
  if (!value) return 'Never opened';
  return new Date(value).toLocaleString();
}

export function ProjectCard({ project, onToggleFavorite, onOpenFolder }) {
  return (
    <article className="ds-project-card">
      <div className="ds-project-card__top">
        <div className="ds-project-card__title-group">
          <Link to={`/projects/${project.id}`} className="ds-project-card__title">
            {project.name}
          </Link>
          <span className="ds-project-card__category">{project.category}</span>
        </div>

        <button
          type="button"
          className={`ds-project-card__fav ${project.is_favorite ? 'is-favorite' : ''}`}
          onClick={() => onToggleFavorite(project)}
          aria-label={project.is_favorite ? `Unfavorite ${project.name}` : `Favorite ${project.name}`}
          title={project.is_favorite ? 'Remove favorite' : 'Mark favorite'}
        >
          <Star size={15} fill={project.is_favorite ? 'currentColor' : 'none'} />
        </button>
      </div>

      <p className="ds-project-card__path mono" title={project.path}>
        {project.path}
      </p>

      {project.description && (
        <p className="ds-project-card__desc">{project.description}</p>
      )}

      <div className="ds-project-card__badges">
        <Badge variant="active">{project.primary_technology}</Badge>
        {(project.detected_frameworks || []).slice(0, 3).map((fw) => (
          <Badge key={fw} variant="muted">
            {fw}
          </Badge>
        ))}
        {project.has_git && (
          <Badge variant="muted">
            <GitBranch size={11} />
            <span>{project.git_branch || 'git'}</span>
          </Badge>
        )}
      </div>

      <div className="ds-project-card__footer">
        <span className="ds-project-card__meta">
          Opened: {formatRelativeDate(project.last_opened_at)}
        </span>
        <div className="ds-project-card__actions">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onOpenFolder(project)}
            title="Open project folder"
          >
            <FolderOpen size={13} />
            <span>Folder</span>
          </Button>
          <Link to={`/projects/${project.id}`}>
            <Button variant="secondary" size="sm">
              Details
            </Button>
          </Link>
        </div>
      </div>
    </article>
  );
}
