import { Activity, CheckSquare, History, Layers, List, Workflow } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import '../Documentation/DocNav.css';

const AUTOMATION_TABS = [
  { to: '/automation', label: 'Overview', icon: Activity, end: true },
  { to: '/automation/workflows', label: 'Workflows', icon: List, end: true },
  { to: '/automation/workflows/new', label: 'Builder', icon: Workflow, end: false },
  { to: '/automation/executions', label: 'Executions', icon: History, end: false },
  { to: '/automation/templates', label: 'Templates', icon: Layers, end: false },
  { to: '/automation/approvals', label: 'Approvals', icon: CheckSquare, end: false },
];

export function AutomationNav({ rightSlot = null }) {
  return (
    <div className="ds-doc-subnav">
      <nav className="ds-doc-subnav__links" aria-label="Workflow Automation sections">
        {AUTOMATION_TABS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `ds-doc-subnav__link ${isActive ? 'is-active' : ''}`
              }
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      {rightSlot && <div className="ds-doc-subnav__right">{rightSlot}</div>}
    </div>
  );
}
