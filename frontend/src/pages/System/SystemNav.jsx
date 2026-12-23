import { Cpu, GitCompareArrows, Layers } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './System.css';

const SYSTEM_TABS = [
  { to: '/system', label: 'Platform & Adapters', icon: Cpu, end: true },
  { to: '/system/capabilities', label: 'Capabilities Matrix', icon: Layers, end: false },
  { to: '/system/versions', label: 'Versions & Updates', icon: GitCompareArrows, end: false },
];

export function SystemNav() {
  return (
    <nav className="ds-sys-nav" aria-label="System intelligence navigation">
      {SYSTEM_TABS.map((tab) => {
        const Icon = tab.icon;
        return (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) => `ds-sys-tab ${isActive ? 'is-active' : ''}`}
          >
            <Icon size={14} aria-hidden="true" />
            <span>{tab.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
}
