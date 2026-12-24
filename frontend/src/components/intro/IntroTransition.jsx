import { AnimatePresence, motion } from 'motion/react';
import { DURATIONS, EASINGS, useMotionPreference } from '../../motion';

export function IntroTransition({ visible, reduceAnimations = false, children }) {
  const { effectiveReduced } = useMotionPreference();
  const isInstant = effectiveReduced || reduceAnimations;

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          className="ds-intro-overlay"
          initial={{ opacity: isInstant ? 1 : 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={
            isInstant
              ? { duration: 0.01 }
              : { duration: DURATIONS.moderate, ease: EASINGS.easeOut }
          }
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
