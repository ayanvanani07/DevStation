import { Clock, FileUp, FolderKanban, KeyRound, Send } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './ApiWorkbenchNav.css';

const SUB_NAV_ITEMS = [
  { to: '/api-workbench', label: 'Workbench', icon: Send, end: true },
  { to: '/api-workbench/collections', label: 'Collections', icon: FolderKanban, end: false },
  { to: '/api-workbench/environments', label: 'Environments', icon: KeyRound, end: false },
  { to: '/api-workbench/history', label: 'History', icon: Clock, end: false },
  { to: '/api-workbench/import-export', label: 'Import / Export', icon: FileUp, end: false },
];

export function ApiWorkbenchNav({ rightSlot = null }) {
  return (
    <div className="ds-api-subnav">
      <nav className="ds-api-subnav__links" aria-label="API Workbench sections">
        {SUB_NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `ds-api-subnav__link ${isActive ? 'is-active' : ''}`
              }
            >
              <Icon size={13} aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      {rightSlot && <div className="ds-api-subnav__right">{rightSlot}</div>}
    </div>
  );
}
