import { X } from 'lucide-react';
import { useEffect } from 'react';
import './Modal.css';

export function Modal({ open, title, subtitle, onClose, children, maxWidth = 600 }) {
  useEffect(() => {
    if (!open) return undefined;
    const handleKey = (event) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="ds-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="ds-modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        style={{ maxWidth: `${maxWidth}px` }}
        onClick={(e) => e.stopPropagation()}
      >
        <header className="ds-modal__header">
          <div>
            <h2 className="ds-modal__title">{title}</h2>
            {subtitle && <p className="ds-modal__subtitle">{subtitle}</p>}
          </div>
          <button
            type="button"
            className="ds-modal__close"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={16} />
          </button>
        </header>
        <div className="ds-modal__body">{children}</div>
      </div>
    </div>
  );
}
