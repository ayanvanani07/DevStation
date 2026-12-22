import { Cloud, FolderGit2, Globe, Rocket } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './HostingNav.css';

const HOSTING_TABS = [
  { to: '/hosting', label: 'Overview', icon: Globe, end: true },
  { to: '/hosting/providers', label: 'Providers', icon: Cloud, end: false },
  { to: '/hosting/projects', label: 'Hosted Projects', icon: FolderGit2, end: false },
  { to: '/hosting/deployments', label: 'Deployments', icon: Rocket, end: false },
];

export function HostingNav({ rightSlot = null }) {
  return (
    <div className="ds-hosting-subnav">
      <nav className="ds-hosting-subnav__links" aria-label="Hosting and deployment sections">
        {HOSTING_TABS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `ds-hosting-subnav__link ${isActive ? 'is-active' : ''}`
              }
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      {rightSlot && <div className="ds-hosting-subnav__right">{rightSlot}</div>}
    </div>
  );
}
