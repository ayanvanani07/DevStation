import { NavLink } from 'react-router-dom';

export function AssistantNav() {
  const items = [
    { label: 'Assistant Workspace', to: '/assistant', end: true },
    { label: 'Providers & Models', to: '/assistant/providers' },
    { label: 'History & Usage', to: '/assistant/history' },
    { label: 'AI Settings & Privacy', to: '/assistant/settings' },
  ];

  return (
    <nav className="ds-tabs" aria-label="AI Assistant sections">
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) => `ds-tab ${isActive ? 'is-active' : ''}`}
        >
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}
