import './Card.css';

export function Card({ title, subtitle, action, actions, children, className = '' }) {
  const headerAction = action ?? actions;
  return (
    <section className={`ds-card ${className}`.trim()}>
      {(title || subtitle || headerAction) && (
        <header className="ds-card__header">
          <div className="ds-card__titles">
            {title && <h2 className="ds-card__title">{title}</h2>}
            {subtitle && <p className="ds-card__subtitle">{subtitle}</p>}
          </div>
          {headerAction && <div className="ds-card__action">{headerAction}</div>}
        </header>
      )}
      <div className="ds-card__body">{children}</div>
    </section>
  );
}
