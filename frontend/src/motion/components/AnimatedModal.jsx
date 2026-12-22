import { AnimatePresence, motion } from 'motion/react';
import { X } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { MOTION_VARIANTS } from '../variants';
import '../../components/common/Modal.css';

export function AnimatedModal({ open, title, subtitle, onClose, children, maxWidth = 600 }) {
  const { resolve } = useMotionPreference();
  const prevFocusRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    prevFocusRef.current = document.activeElement;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleKey = (event) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => {
      window.removeEventListener('keydown', handleKey);
      document.body.style.overflow = prevOverflow;
      if (prevFocusRef.current && typeof prevFocusRef.current.focus === 'function') {
        prevFocusRef.current.focus();
      }
    };
  }, [open, onClose]);

  const backdropVariants = resolve(MOTION_VARIANTS.fade);
  const dialogVariants = resolve(MOTION_VARIANTS.modal);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="ds-modal-backdrop"
          role="presentation"
          onClick={onClose}
          variants={backdropVariants}
          initial="initial"
          animate="animate"
          exit="exit"
        >
          <motion.div
            className="ds-modal"
            role="dialog"
            aria-modal="true"
            aria-label={title}
            style={{ maxWidth: `${maxWidth}px` }}
            onClick={(e) => e.stopPropagation()}
            variants={dialogVariants}
            initial="initial"
            animate="animate"
            exit="exit"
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
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
