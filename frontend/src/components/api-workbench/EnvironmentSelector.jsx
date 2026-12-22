import { Link } from 'react-router-dom';
import './EnvironmentSelector.css';

export function EnvironmentSelector({ environments, selectedEnvId, onChange }) {
  return (
    <div className="ds-env-selector">
      <label htmlFor="wb-env-select" className="ds-env-selector__label">
        Environment
      </label>
      <select
        id="wb-env-select"
        className="ds-input ds-env-selector__select"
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
      <Link to="/api-workbench/environments" className="ds-env-selector__manage">
        Manage
      </Link>
    </div>
  );
}
