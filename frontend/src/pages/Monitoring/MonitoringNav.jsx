import { NavLink } from 'react-router-dom';
import {
  Activity,
  Bell,
  Container,
  Cpu,
  Gauge,
  Server,
  Settings,
  TerminalSquare,
} from 'lucide-react';
import './Monitoring.css';

const TABS = [
  { to: '/monitoring', label: 'Overview', icon: Gauge, end: true },
  { to: '/monitoring/system', label: 'System Metrics', icon: Cpu, end: false },
  { to: '/monitoring/processes', label: 'Processes', icon: TerminalSquare, end: false },
  { to: '/monitoring/servers', label: 'Local Servers', icon: Server, end: false },
  { to: '/monitoring/docker', label: 'Docker', icon: Container, end: false },
  { to: '/monitoring/activity', label: 'Activity Timeline', icon: Activity, end: false },
  { to: '/monitoring/alerts', label: 'Alerts', icon: Bell, end: false },
  { to: '/monitoring/settings', label: 'Preferences', icon: Settings, end: false },
];

export function MonitoringNav() {
  return (
    <nav className="mon-subnav" aria-label="Monitoring sections">
      {TABS.map((tab) => {
        const Icon = tab.icon;
        return (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              `mon-subnav-link ${isActive ? 'mon-subnav-link--active' : ''}`
            }
          >
            <Icon size={15} />
            <span>{tab.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
}
