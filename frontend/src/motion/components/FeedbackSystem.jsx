import { AnimatePresence, motion } from 'motion/react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { CheckCircle2, Info, X, AlertTriangle } from 'lucide-react';
import NProgress from 'nprogress';
import { ToastContext } from '../hooks/toastContextStore';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { MOTION_VARIANTS } from '../variants';
import './AnimatedPrimitives.css';

NProgress.configure({
  showSpinner: false,
  trickleSpeed: 120,
  minimum: 0.12,
});

export function TopProgressBar({ active = false }) {
  useEffect(() => {
    if (active) {
      NProgress.start();
    } else {
      NProgress.done();
    }
    return () => {
      NProgress.done();
    };
  }, [active]);

  return null;
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const timersRef = useRef(new Map());
  const { resolve } = useMotionPreference();

  const dismissToast = useCallback((id) => {
    const t = timersRef.current.get(id);
    if (t) {
      window.clearTimeout(t);
      timersRef.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    ({ title, message = '', variant = 'info', duration = 4000 }) => {
      const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, title, message, variant }]);
      if (duration > 0 && typeof window !== 'undefined') {
        const timer = window.setTimeout(() => dismissToast(id), duration);
        timersRef.current.set(id, timer);
      }
      return id;
    },
    [dismissToast]
  );

  useEffect(() => {
    const map = timersRef.current;
    return () => {
      map.forEach((timer) => window.clearTimeout(timer));
      map.clear();
    };
  }, []);

  const value = useMemo(() => ({ pushToast, dismissToast }), [pushToast, dismissToast]);
  const toastVariant = resolve(MOTION_VARIANTS.fadeLeft);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="ds-toast-stack" role="region" aria-label="Notifications" aria-live="polite">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              className={`ds-toast ds-toast--${t.variant}`}
              variants={toastVariant}
              initial="initial"
              animate="animate"
              exit="exit"
              layout
            >
              <div className="ds-toast__icon" aria-hidden="true">
                {t.variant === 'error' ? (
                  <AlertTriangle size={15} />
                ) : t.variant === 'success' ? (
                  <CheckCircle2 size={15} />
                ) : (
                  <Info size={15} />
                )}
              </div>
              <div className="ds-toast__content">
                <div className="ds-toast__title">{t.title}</div>
                {t.message && <div className="ds-toast__msg">{t.message}</div>}
              </div>
              <button
                type="button"
                className="ds-icon-btn"
                onClick={() => dismissToast(t.id)}
                aria-label="Dismiss notification"
              >
                <X size={13} />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}
