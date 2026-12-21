import { Badge } from '../ui/Badge';
import './ToolDetails.css';

export function ToolDetails({ tool, pythonDetails, nodeDetails }) {
  return (
    <div className="ds-tool-details">
      <div className="ds-tool-details__grid">
        <div>
          <div className="ds-section-heading">Diagnostics</div>
          <p className="ds-tool-details__msg">{tool.diagnostic_message}</p>
          <div className="ds-tool-details__meta">
            <Badge variant="muted">Source: {tool.installation_source}</Badge>
            <Badge variant={tool.in_path ? 'active' : 'muted'}>
              {tool.in_path ? 'In PATH' : 'Not in PATH'}
            </Badge>
          </div>
        </div>

        {tool.installations?.length > 0 && (
          <div>
            <div className="ds-section-heading">
              Detected Installations ({tool.installations.length})
            </div>
            <ul className="ds-tool-details__list">
              {tool.installations.map((inst) => (
                <li key={inst.executable_path} className="mono">
                  <span>{inst.executable_path}</span>
                  {inst.version && <Badge variant="muted">v{inst.version}</Badge>}
                  {inst.label && <Badge variant="muted">{inst.label}</Badge>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {tool.tool_id === 'git' && tool.details && (
        <div className="ds-tool-details__extra mono">
          <span>
            Global config: {tool.details.global_config_available ? 'Available' : 'Not set'}
          </span>
          <span>
            Default branch: {tool.details.default_branch || 'Git default'}
          </span>
        </div>
      )}

      {tool.tool_id === 'docker' && tool.details && (
        <div className="ds-tool-details__extra mono">
          <span>Engine status: {tool.details.engine_status || 'unknown'}</span>
          {tool.details.server_version && (
            <span>Server version: {tool.details.server_version}</span>
          )}
        </div>
      )}

      {pythonDetails && (
        <div className="ds-tool-details__sub">
          <div className="ds-section-heading">
            Python Interpreters & Project Virtual Environments
          </div>
          <p className="ds-tool-details__msg mono">
            Agent interpreter: {pythonDetails.current_agent_interpreter}
          </p>
          {pythonDetails.virtual_environments?.length > 0 ? (
            <ul className="ds-tool-details__list">
              {pythonDetails.virtual_environments.map((venv) => (
                <li key={venv.venv_path} className="mono">
                  <span>{venv.venv_path}</span>
                  {venv.version && <Badge variant="active">Python {venv.version}</Badge>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="ds-tool-details__msg">
              No virtual environments detected inside registered projects.
            </p>
          )}
        </div>
      )}

      {nodeDetails && nodeDetails.version_managers?.length > 0 && (
        <div className="ds-tool-details__sub">
          <div className="ds-section-heading">Node Version Managers</div>
          <ul className="ds-tool-details__list">
            {nodeDetails.version_managers.map((mgr) => (
              <li key={mgr.name} className="mono">
                <span>
                  {mgr.name} {mgr.version ? `(${mgr.version})` : ''} — {mgr.executable}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
