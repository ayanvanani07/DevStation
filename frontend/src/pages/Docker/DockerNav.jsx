import { Box, HardDrive, Layers, Network, Server, Workflow } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import './DockerNav.css';

const DOCKER_TABS = [
  { to: '/docker', label: 'Overview', icon: Server, end: true },
  { to: '/docker/containers', label: 'Containers', icon: Box, end: false },
  { to: '/docker/images', label: 'Images', icon: Layers, end: false },
  { to: '/docker/volumes', label: 'Volumes', icon: HardDrive, end: false },
  { to: '/docker/networks', label: 'Networks', icon: Network, end: false },
  { to: '/docker/compose', label: 'Compose', icon: Workflow, end: false },
];

export function DockerNav({ rightSlot = null }) {
  return (
    <div className="ds-docker-subnav">
      <nav className="ds-docker-subnav__links" aria-label="Docker and DevOps sections">
        {DOCKER_TABS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `ds-docker-subnav__link ${isActive ? 'is-active' : ''}`
              }
            >
              <Icon size={14} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      {rightSlot && <div className="ds-docker-subnav__right">{rightSlot}</div>}
    </div>
  );
}
