import { PanelLeftClose, PanelLeftOpen, TerminalSquare } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { NAVIGATION_SECTIONS } from '../../routes/navigation';
import './Sidebar.css';

export function Sidebar({ collapsed, onToggle }) {
  return (
    <aside
      className={`ds-sidebar ${collapsed ? 'ds-sidebar--collapsed' : ''}`}
      aria-label="Primary navigation"
    >
      <div className="ds-sidebar__brand">
        <div className="ds-sidebar__logo">
          <TerminalSquare size={18} strokeWidth={1.75} aria-hidden="true" />
          {!collapsed && <span className="ds-sidebar__name">DevStation</span>}
        </div>
        <button
          type="button"
          className="ds-sidebar__collapse-btn"
          onClick={onToggle}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
        </button>
      </div>

      <nav className="ds-sidebar__nav">
        {NAVIGATION_SECTIONS.map((section) => (
          <div key={section.id} className="ds-sidebar__section">
            {!collapsed && <div className="ds-sidebar__section-label">{section.label}</div>}
            <ul className="ds-sidebar__list">
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.id}>
                    <NavLink
                      to={item.path}
                      end={item.path === '/'}
                      title={collapsed ? `${item.label} (Phase ${item.phase})` : undefined}
                      className={({ isActive }) =>
                        `ds-sidebar__link ${isActive ? 'ds-sidebar__link--active' : ''} ${
                          !item.implemented ? 'ds-sidebar__link--planned' : ''
                        }`.trim()
                      }
                    >
                      <Icon size={16} strokeWidth={1.75} className="ds-sidebar__icon" />
                      {!collapsed && (
                        <>
                          <span className="ds-sidebar__link-text">{item.label}</span>
                          {!item.implemented && (
                            <span className="ds-sidebar__phase">P{item.phase}</span>
                          )}
                        </>
                      )}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="ds-sidebar__footer">
        {!collapsed ? (
          <div className="ds-sidebar__version mono">v0.1.0 · Phase 1</div>
        ) : (
          <div className="ds-sidebar__version mono" title="DevStation v0.1.0">
            0.1
          </div>
        )}
      </div>
    </aside>
  );
}
