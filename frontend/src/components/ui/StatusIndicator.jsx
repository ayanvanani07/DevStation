import './StatusIndicator.css';

export function StatusIndicator({ state = 'loading', label }) {
  return (
    <span className={`ds-status ds-status--${state}`} role="status">
      <span className="ds-status__dot" aria-hidden="true" />
      <span className="ds-status__label">{label}</span>
    </span>
  );
}
