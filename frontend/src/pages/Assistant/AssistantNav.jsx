import { NavLink } from 'react-router-dom';

export function AssistantNav() {
  const items = [
    { label: 'Workspace', to: '/assistant', end: true },
    { label: 'Autonomous Tasks', to: '/assistant/tasks' },
    { label: 'Providers', to: '/assistant/providers' },
    { label: 'Models & Hardware', to: '/assistant/models' },
    { label: 'Tools, Browser & MCP', to: '/assistant/tools' },
    { label: 'Permissions & Memory', to: '/assistant/permissions' },
    { label: 'History & Usage', to: '/assistant/history' },
    { label: 'Settings', to: '/assistant/settings' },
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
