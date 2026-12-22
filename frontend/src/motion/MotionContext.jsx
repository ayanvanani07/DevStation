import { useCallback, useEffect, useMemo, useState } from 'react';
import { MotionConfig } from 'motion/react';
import { MotionContext } from './hooks/motionContextStore';
import {
  MOTION_MODES,
  MOTION_STORAGE_KEY,
  prefersSystemReducedMotion,
  readStoredMotionMode,
} from './reducedMotion';

export function DevStationMotionProvider({ children }) {
  const [mode, setModeState] = useState(readStoredMotionMode);
  const [systemReduced, setSystemReduced] = useState(prefersSystemReducedMotion);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return undefined;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = (e) => setSystemReduced(Boolean(e.matches));
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);

  useEffect(() => {
    if (typeof document === 'undefined') return;
    document.documentElement.setAttribute('data-motion', mode);
  }, [mode]);

  const setMode = useCallback((next) => {
    if (!MOTION_MODES.includes(next)) return;
    setModeState(next);
    try {
      window.localStorage.setItem(MOTION_STORAGE_KEY, next);
    } catch {
      // Ignore storage failures in private environments
    }
  }, []);

  const effectiveReduced = mode === 'reduced' || (mode === 'system' && systemReduced);
  const minimalMode = mode === 'minimal';

  const value = useMemo(
    () => ({ mode, effectiveReduced, minimalMode, setMode }),
    [mode, effectiveReduced, minimalMode, setMode]
  );

  return (
    <MotionContext.Provider value={value}>
      <MotionConfig reducedMotion={effectiveReduced ? 'always' : 'user'}>
        {children}
      </MotionConfig>
    </MotionContext.Provider>
  );
}
