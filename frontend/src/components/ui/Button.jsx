import './Button.css';

export function Button({
  children,
  variant = 'secondary',
  size = 'md',
  type = 'button',
  disabled = false,
  onClick,
  className = '',
  ...rest
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={`ds-btn ds-btn--${variant} ds-btn--${size} ${className}`.trim()}
      {...rest}
    >
      {children}
    </button>
  );
}
