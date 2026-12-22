import {
  Activity,
  FileSearch,
  FlaskConical,
  FolderGit2,
  Percent,
  Sliders,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './QualityNav.css';

const QUALITY_TABS = [
  { to: '/quality', label: 'Overview', icon: Activity, end: true },
  { to: '/quality/projects', label: 'Project Quality', icon: FolderGit2, end: false },
  { to: '/quality/tests', label: 'Test Runner', icon: FlaskConical, end: false },
  { to: '/quality/coverage', label: 'Coverage', icon: Percent, end: false },
  { to: '/quality/analysis', label: 'Lint & Types', icon: FileSearch, end: false },
  { to: '/quality/profiles', label: 'Profiles', icon: Sliders, end: false },
];

export function QualityNav({ rightSlot = null }) {
  return (
    <div className="ds-quality-subnav">
      <nav className="ds-quality-subnav__links" aria-label="Testing and Code Quality sections">
        {QUALITY_TABS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `ds-quality-subnav__link ${isActive ? 'is-active' : ''}`
              }
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      {rightSlot && <div className="ds-quality-subnav__right">{rightSlot}</div>}
    </div>
  );
}
