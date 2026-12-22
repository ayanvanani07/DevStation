import { ChevronDown, Settings2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import './EnvironmentSelector.css';

export function EnvironmentSelector({ environments, selectedEnvId, onChange }) {
  const hasActive = Boolean(selectedEnvId);

  return (
    <div className={`ds-env-pill ${hasActive ? 'is-active' : ''}`}>
      <span
        className={`ds-env-pill__dot ${hasActive ? 'is-active' : ''}`}
        aria-hidden="true"
      />
      <div className="ds-env-pill__select-wrap">
        <select
          id="wb-env-select"
          className="ds-env-pill__select"
          aria-label="Active API Environment"
          value={selectedEnvId || ''}
          onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
        >
          <option value="">No Environment</option>
          {environments.map((env) => (
            <option key={env.id} value={env.id}>
              {env.name} ({env.scope}){env.is_active ? ' · Active' : ''}
            </option>
          ))}
        </select>
        <ChevronDown size={13} className="ds-env-pill__chevron" aria-hidden="true" />
      </div>
      <span className="ds-env-pill__divider" aria-hidden="true" />
      <Link
        to="/api-workbench/environments"
        className="ds-env-pill__manage"
        title="Manage Environments"
        aria-label="Manage environments"
      >
        <Settings2 size={14} />
      </Link>
    </div>
  );
}
