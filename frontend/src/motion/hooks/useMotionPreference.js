import { useMotionContext } from './motionContextStore';
import { prefersSystemReducedMotion, resolveVariants } from '../reducedMotion';

export function useMotionPreference() {
  const ctx = useMotionContext();
  const sysReduced = prefersSystemReducedMotion();
  return {
    ...ctx,
    resolve: (variants) => resolveVariants(variants, ctx.mode, sysReduced),
  };
}
