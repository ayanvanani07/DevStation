import { BookOpen, Code2, Eye, FileCode, FolderTree, Pencil, Sparkles } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './DocNav.css';

const DOC_TABS = [
  { to: '/documentation', label: 'Overview', icon: BookOpen, end: true },
  { to: '/documentation/projects', label: 'Explorer', icon: FolderTree, end: false },
  { to: '/documentation/viewer', label: 'Viewer', icon: Eye, end: false },
  { to: '/documentation/editor', label: 'Markdown Editor', icon: Pencil, end: false },
  { to: '/documentation/generator', label: 'Generator', icon: Sparkles, end: false },
  { to: '/documentation/api', label: 'API Docs', icon: FileCode, end: false },
  { to: '/snippets', label: 'Snippets', icon: Code2, end: false },
];

export function DocNav({ rightSlot = null }) {
  return (
    <div className="ds-doc-subnav">
      <nav className="ds-doc-subnav__links" aria-label="Documentation and Snippets sections">
        {DOC_TABS.map((item) => {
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
