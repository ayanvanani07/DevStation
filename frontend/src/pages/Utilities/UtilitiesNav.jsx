import { Braces, Binary, FileCode2, KeyRound, Type, Wrench } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import '../Documentation/DocNav.css';

const UTIL_TABS = [
  { to: '/utilities', label: 'All Utilities', icon: Wrench, end: true },
  { to: '/utilities/json', label: 'JSON', icon: Braces, end: false },
  { to: '/utilities/yaml', label: 'YAML', icon: FileCode2, end: false },
  { to: '/utilities/encoding', label: 'Encoding', icon: Binary, end: false },
  { to: '/utilities/text', label: 'Text', icon: Type, end: false },
  { to: '/utilities/security', label: 'Hashes & JWT', icon: KeyRound, end: false },
  { to: '/utilities/developer', label: 'Dev Tools', icon: Wrench, end: false },
];

export function UtilitiesNav({ rightSlot = null }) {
  return (
    <div className="ds-doc-subnav">
      <nav className="ds-doc-subnav__links" aria-label="Developer Utilities">
        {UTIL_TABS.map((item) => {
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
