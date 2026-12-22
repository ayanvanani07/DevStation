import { AnimatePresence, motion } from 'motion/react';
import { X } from 'lucide-react';
import { useEffect } from 'react';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { MOTION_VARIANTS } from '../variants';
import './AnimatedPrimitives.css';

export function AnimatedDrawer({
  open,
  title,
  side = 'right',
  width = 360,
  onClose,
  children,
}) {
  const { resolve } = useMotionPreference();

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const drawerVariant = resolve(side === 'left' ? MOTION_VARIANTS.drawerLeft : MOTION_VARIANTS.drawerRight);
  const backdropVariant = resolve(MOTION_VARIANTS.fade);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="ds-drawer-backdrop"
          role="presentation"
          onClick={onClose}
          variants={backdropVariant}
          initial="initial"
          animate="animate"
          exit="exit"
        >
          <motion.aside
            className={`ds-drawer ds-drawer--${side}`}
            role="dialog"
            aria-modal="true"
            aria-label={title}
            style={{ width: `min(100vw, ${width}px)` }}
            onClick={(e) => e.stopPropagation()}
            variants={drawerVariant}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <header className="ds-drawer__header">
              <strong className="ds-drawer__title">{title}</strong>
              <button type="button" className="ds-modal__close" onClick={onClose} aria-label="Close panel">
                <X size={16} />
              </button>
            </header>
            <div className="ds-drawer__body">{children}</div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
