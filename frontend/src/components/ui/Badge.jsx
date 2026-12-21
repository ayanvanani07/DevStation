import './Badge.css';

export function Badge({ children, variant = 'default' }) {
  return <span className={`ds-badge ds-badge--${variant}`}>{children}</span>;
}
