import { motion } from 'motion/react';
import { PanelLeftClose, PanelLeftOpen, TerminalSquare } from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';
import { APP_VERSION } from '../../constants/version';
import { TRANSITIONS, useMotionPreference } from '../../motion';
import { NAVIGATION_SECTIONS } from '../../routes/navigation';
import './Sidebar.css';

export function Sidebar({ collapsed, onToggle, onNavigate, isMobileDrawer = false }) {
  const { effectiveReduced } = useMotionPreference();
  const isCompact = collapsed && !isMobileDrawer;

  return (
    <aside
      className={`ds-sidebar ${isCompact ? 'ds-sidebar--collapsed' : ''} ${isMobileDrawer ? 'ds-sidebar--drawer' : ''
        }`.trim()}
      aria-label="Primary navigation"
    >
      {!isMobileDrawer && (
        <div className="ds-sidebar__brand">
          <Link to="/" className="ds-sidebar__logo" aria-label="DevStation home">
            <span className="ds-sidebar__logo-mark" aria-hidden="true">
              <TerminalSquare size={15} strokeWidth={1.9} />
            </span>
            {!collapsed && <span className="ds-sidebar__name">DevStation</span>}
          </Link>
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
      )}

      <nav className="ds-sidebar__nav">
        {NAVIGATION_SECTIONS.map((section, sectionIdx) => (
          <div key={section.id} className="ds-sidebar__section">
            {isCompact ? (
              sectionIdx > 0 && (
                <div className="ds-sidebar__section-divider" aria-hidden="true" />
              )
            ) : (
              <div className="ds-sidebar__section-label">{section.label}</div>
            )}
            <ul className="ds-sidebar__list">
              {section.items.map((item) => {
                const Icon = item.icon;
                const tooltip = isCompact
                  ? `${item.label}${!item.implemented ? ` (Phase ${item.phase})` : ''}`
                  : undefined;

                return (
                  <li key={item.id}>
                    <NavLink
                      to={item.path}
                      end={item.path === '/'}
                      onClick={() => onNavigate?.()}
                      title={tooltip}
                      aria-label={isCompact ? item.label : undefined}
                      className={({ isActive }) =>
                        `ds-sidebar__link ${isActive ? 'ds-sidebar__link--active' : ''} ${!item.implemented ? 'ds-sidebar__link--planned' : ''
                          }`.trim()
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive &&
                            (effectiveReduced ? (
                              <span
                                className="ds-sidebar__active-pill"
                                aria-hidden="true"
                              />
                            ) : (
                              <motion.span
                                layoutId={
                                  isMobileDrawer ? 'ds-drawer-active' : 'ds-sidebar-active'
                                }
                                className="ds-sidebar__active-pill"
                                transition={TRANSITIONS.springSnappy}
                                aria-hidden="true"
                              />
                            ))}
                          <Icon
                            size={16}
                            strokeWidth={isActive ? 2 : 1.75}
                            className="ds-sidebar__icon"
                            aria-hidden="true"
                          />
                          {!isCompact && (
                            <>
                              <span className="ds-sidebar__link-text">{item.label}</span>
                              {!item.implemented && (
                                <span className="ds-sidebar__phase">P{item.phase}</span>
                              )}
                            </>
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
        {!isCompact ? (
          <>
            <span className="ds-sidebar__footer-label">DevStation</span>
            <span className="ds-sidebar__version mono">v{APP_VERSION}</span>
          </>
        ) : (
          <span
            className="ds-sidebar__version mono"
            title={`DevStation v${APP_VERSION}`}
          >
            {APP_VERSION.split('.').slice(0, 2).join('.')}
          </span>
        )}
      </div>
    </aside>
  );
}
