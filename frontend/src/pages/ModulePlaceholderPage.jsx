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
        subtitle={`Scheduled for Phase ${module.phase} of the DevStation roadmap`}
        action={<Badge variant="muted">Planned · Not Implemented</Badge>}
      >
        <div className="ds-planned__body">
          <div className="ds-planned__icon-box">
            <Icon size={22} strokeWidth={1.75} />
          </div>
          <p className="ds-planned__description">{module.description}</p>
          <p className="ds-planned__note">
            DevStation is currently in Phase 1 (Foundation & Application Shell). This module will
            be implemented with real local integrations and backend services in Phase {module.phase}
            .
          </p>
          <div className="ds-planned__actions">
            <Link to="/">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={14} />
                <span>Back to Overview</span>
              </Button>
            </Link>
          </div>
        </div>
      </Card>
    </div>
  );
}
