import { AnimatedTabs } from '../../motion';
import './Assistant.css';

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
    <div className="ds-ai-subnav-wrap">
      <AnimatedTabs
        items={items}
        layoutGroup="assistant-subnav"
        ariaLabel="AI Assistant sections"
      />
    </div>
  );
}
