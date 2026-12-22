import { motion } from 'motion/react';
import { Loader2 } from 'lucide-react';
import { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { MOTION_VARIANTS } from '../variants';
import './AnimatedPrimitives.css';

const LazyDotLottie = lazy(() =>
  import('@lottiefiles/dotlottie-react').then((mod) => ({ default: mod.DotLottieReact }))
);

export function AnimatedList({ children, className = '' }) {
  const { resolve } = useMotionPreference();
  return (
    <motion.div
      variants={resolve(MOTION_VARIANTS.staggerContainer)}
      initial="initial"
      animate="animate"
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function AnimatedListItem({ children, className = '' }) {
  const { resolve } = useMotionPreference();
  return (
    <motion.div variants={resolve(MOTION_VARIANTS.staggerItem)} className={className}>
      {children}
    </motion.div>
  );
}

export function Spinner({ size = 14, label = 'Loading' }) {
  return (
    <span className="ds-inline-spinner" role="status" aria-label={label}>
      <Loader2 size={size} className="ds-spin" />
    </span>
  );
}

export function InlineLoader({ label = 'Loading...' }) {
  return (
    <span className="ds-inline-loader" role="status" aria-busy="true">
      <Loader2 size={13} className="ds-spin" />
      <span>{label}</span>
    </span>
  );
}

export function ProgressBar({ value = null, label = '' }) {
  const isDeterminate = typeof value === 'number' && Number.isFinite(value);
  const clamped = isDeterminate ? Math.max(0, Math.min(100, value)) : 0;

  return (
    <div className="ds-progress" role="progressbar" aria-label={label || 'Progress'} aria-valuenow={isDeterminate ? clamped : undefined} aria-valuemin={0} aria-valuemax={100}>
      {isDeterminate ? (
        <div className="ds-progress__fill" style={{ width: `${clamped}%` }} />
      ) : (
        <div className="ds-progress__indeterminate" />
      )}
    </div>
  );
}

export function AnimatedCounter({ value, decimals = 0, suffix = '' }) {
  const num = Number(value);
  const valid = Number.isFinite(num);
  const { effectiveReduced } = useMotionPreference();
  const [display, setDisplay] = useState(valid ? num : 0);
  const prevRef = useRef(valid ? num : 0);

  useEffect(() => {
    if (!valid) return undefined;
    if (effectiveReduced) {
      prevRef.current = num;
      queueMicrotask(() => setDisplay(num));
      return undefined;
    }
    const start = prevRef.current;
    const diff = num - start;
    if (Math.abs(diff) < 0.001) {
      prevRef.current = num;
      return undefined;
    }
    let frameId = 0;
    const duration = 220;
    const t0 = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(start + diff * eased);
      if (p < 1) {
        frameId = window.requestAnimationFrame(tick);
      } else {
        prevRef.current = num;
      }
    };
    frameId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frameId);
  }, [num, valid, effectiveReduced]);

  if (!valid) return <span>—</span>;
  const formatted = decimals > 0 ? display.toFixed(decimals) : Math.round(display).toString();
  return <span>{formatted}{suffix}</span>;
}

export function EmptyState({
  icon: Icon,
  lottieSrc = null,
  title,
  description,
  action = null,
}) {
  const { effectiveReduced } = useMotionPreference();

  return (
    <div className="ds-empty-state">
      {lottieSrc && !effectiveReduced ? (
        <Suspense fallback={Icon ? <Icon size={24} className="ds-empty-state__icon" /> : null}>
          <div className="ds-empty-state__lottie">
            <LazyDotLottie src={lottieSrc} loop autoplay />
          </div>
        </Suspense>
      ) : (
        Icon && (
          <div className="ds-empty-state__icon-box">
            <Icon size={20} strokeWidth={1.75} />
          </div>
        )
      )}
      <strong className="ds-empty-state__title">{title}</strong>
      {description && <p className="ds-empty-state__desc">{description}</p>}
      {action && <div className="ds-empty-state__action">{action}</div>}
    </div>
  );
}
