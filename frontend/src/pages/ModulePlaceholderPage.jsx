import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import './ModulePlaceholderPage.css';

export function ModulePlaceholderPage({ module }) {
  const Icon = module.icon;

  return (
    <div className="ds-planned">
      <Card
        title={module.label}
        subtitle={`Phase ${module.phase}`}
        action={<Badge variant="muted">Planned</Badge>}
      >
        <div className="ds-planned__body">
          <div className="ds-planned__heading">
            <Icon size={18} strokeWidth={1.75} className="ds-planned__icon" aria-hidden="true" />
            <p className="ds-planned__description">{module.description}</p>
          </div>

          <p className="ds-planned__note">
            This module is not implemented yet. Local integrations and backend services are
            scheduled for Phase {module.phase}.
          </p>

          <div className="ds-planned__meta mono">
            <span>
              <strong>Status:</strong> Not implemented
            </span>
            {module.path && (
              <span>
                <strong>Route:</strong> {module.path}
              </span>
            )}
          </div>

          <div className="ds-planned__actions">
            <Link to="/">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={13} />
                <span>Back to Overview</span>
              </Button>
            </Link>
          </div>
        </div>
      </Card>
    </div>
  );
}
