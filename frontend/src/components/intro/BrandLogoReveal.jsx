import { motion } from 'motion/react';
import { DURATIONS, EASINGS, useMotionPreference } from '../../motion';

export function BrandLogoReveal({
  size = 54,
  reduceAnimations = false,
  disableDecorative = false,
  className = '',
}) {
  const { effectiveReduced, minimalMode } = useMotionPreference();
  const isInstant = effectiveReduced || reduceAnimations;
  const skipStrokeDraw = isInstant || minimalMode || disableDecorative;

  return (
    <motion.div
      className={`ds-intro-logo ${className}`.trim()}
      initial={isInstant ? { opacity: 1, scale: 1 } : { opacity: 0, scale: 0.92 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={
        isInstant
          ? { duration: 0.01 }
          : { duration: DURATIONS.moderate, ease: EASINGS.easeOut }
      }
      aria-hidden="true"
    >
      <svg viewBox="0 0 64 64" width={size} height={size} fill="none">
        <motion.rect
          x="6"
          y="6"
          width="52"
          height="52"
          rx="12"
          stroke="#F4F4F5"
          strokeWidth="2"
          initial={skipStrokeDraw ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0.4 }}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={
            skipStrokeDraw
              ? { duration: 0.01 }
              : { duration: DURATIONS.special, ease: EASINGS.easeOut }
          }
        />
        <motion.path
          d="M21 24L31 32L21 40"
          stroke="#F4F4F5"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={skipStrokeDraw ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 }}
          animate={{ pathLength: 1, opacity: 1 }}
          transition={
            skipStrokeDraw
              ? { duration: 0.01 }
              : { duration: DURATIONS.slow, delay: 0.12, ease: EASINGS.easeOut }
          }
        />
        <motion.line
          x1="34"
          y1="40"
          x2="44"
          y2="40"
          stroke="#A1A1AA"
          strokeWidth="2.5"
          strokeLinecap="round"
          initial={isInstant ? { opacity: 1 } : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={
            isInstant ? { duration: 0.01 } : { duration: DURATIONS.normal, delay: 0.24 }
          }
        />
      </svg>
    </motion.div>
  );
}
