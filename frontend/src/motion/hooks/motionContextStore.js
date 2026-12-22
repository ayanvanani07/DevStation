import { createContext, useContext } from 'react';

export const MotionContext = createContext({
  mode: 'system',
  effectiveReduced: false,
  minimalMode: false,
  setMode: () => {},
});

export function useMotionContext() {
  return useContext(MotionContext);
}
