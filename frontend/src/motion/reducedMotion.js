import { TRANSITIONS } from './transitions';

export const MOTION_MODES = ['system', 'reduced', 'minimal', 'balanced'];
export const MOTION_STORAGE_KEY = 'devstation_motion_mode';

export function readStoredMotionMode() {
  if (typeof window === 'undefined') return 'system';
  try {
    const val = window.localStorage.getItem(MOTION_STORAGE_KEY);
    return MOTION_MODES.includes(val) ? val : 'system';
  } catch {
    return 'system';
  }
}

export function prefersSystemReducedMotion() {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Resolve reduced-motion-safe variant set given current preference mode.
 * Minimal & reduced modes replace positional slides/scales with opacity-only transitions.
 */
export function resolveVariants(variants, mode = 'system', systemPrefersReduced = false) {
  const isReduced = mode === 'reduced' || (mode === 'system' && systemPrefersReduced);
  if (isReduced) {
    return {
      initial: { opacity: 0 },
      animate: { opacity: 1, transition: { duration: 0.01 } },
      exit: { opacity: 0, transition: { duration: 0.01 } },
    };
  }
  if (mode === 'minimal') {
    return {
      initial: { opacity: 0 },
      animate: { opacity: 1, transition: TRANSITIONS.fast },
      exit: { opacity: 0, transition: TRANSITIONS.instant },
    };
  }
  return variants;
}
