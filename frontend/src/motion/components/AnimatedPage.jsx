import { motion } from 'motion/react';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { MOTION_VARIANTS } from '../variants';

export function AnimatedPage({ children, className = '' }) {
  const { resolve } = useMotionPreference();
  const variants = resolve(MOTION_VARIANTS.pageTransition);

  return (
    <motion.div
      variants={variants}
      initial="initial"
      animate="animate"
      exit="exit"
      className={className}
    >
      {children}
    </motion.div>
  );
}

export const PageTransition = AnimatedPage;
