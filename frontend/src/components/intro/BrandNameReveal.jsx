import { motion } from 'motion/react';
import { DURATIONS, EASINGS, useMotionPreference } from '../../motion';

export function BrandNameReveal({
  title = 'DEVSTATION',
  tagline = 'LOCAL-FIRST DEVELOPER COMMAND CENTER',
  reduceAnimations = false,
  className = '',
}) {
  const { effectiveReduced, minimalMode } = useMotionPreference();
  const isInstant = effectiveReduced || reduceAnimations;
  const noSlide = isInstant || minimalMode;

  return (
    <motion.div
      className={`ds-intro-brand-text ${className}`.trim()}
      initial={noSlide ? { opacity: isInstant ? 1 : 0 } : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={
        isInstant
          ? { duration: 0.01 }
          : { duration: DURATIONS.moderate, delay: 0.1, ease: EASINGS.easeOut }
      }
    >
      <div className="ds-intro-wordmark">{title}</div>
      {tagline ? <div className="ds-intro-tagline">{tagline}</div> : null}
    </motion.div>
  );
}
