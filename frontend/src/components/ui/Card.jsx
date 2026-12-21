import './Card.css';

export function Card({ title, subtitle, action, children, className = '' }) {
  return (
    <section className={`ds-card ${className}`.trim()}>
      {(title || subtitle || action) && (
        <header className="ds-card__header">
          <div className="ds-card__titles">
            {title && <h2 className="ds-card__title">{title}</h2>}
            {subtitle && <p className="ds-card__subtitle">{subtitle}</p>}
          </div>
          {action && <div className="ds-card__action">{action}</div>}
        </header>
      )}
      <div className="ds-card__body">{children}</div>
    </section>
  );
}
