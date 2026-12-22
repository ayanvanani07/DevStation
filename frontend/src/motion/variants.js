import { TRANSITIONS } from './transitions';

export const MOTION_VARIANTS = {
  fade: {
    initial: { opacity: 0 },
    animate: { opacity: 1, transition: TRANSITIONS.fast },
    exit: { opacity: 0, transition: TRANSITIONS.instant },
  },
  fadeUp: {
    initial: { opacity: 0, y: 10 },
    animate: { opacity: 1, y: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, y: -6, transition: TRANSITIONS.fast },
  },
  fadeDown: {
    initial: { opacity: 0, y: -8 },
    animate: { opacity: 1, y: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, y: -4, transition: TRANSITIONS.fast },
  },
  fadeLeft: {
    initial: { opacity: 0, x: 14 },
    animate: { opacity: 1, x: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, x: 10, transition: TRANSITIONS.fast },
  },
  fadeRight: {
    initial: { opacity: 0, x: -14 },
    animate: { opacity: 1, x: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, x: -10, transition: TRANSITIONS.fast },
  },
  scaleIn: {
    initial: { opacity: 0, scale: 0.96 },
    animate: { opacity: 1, scale: 1, transition: TRANSITIONS.normal },
    exit: { opacity: 0, scale: 0.97, transition: TRANSITIONS.fast },
  },
  modal: {
    initial: { opacity: 0, scale: 0.97, y: 8 },
    animate: { opacity: 1, scale: 1, y: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, scale: 0.98, y: 4, transition: TRANSITIONS.fast },
  },
  drawerRight: {
    initial: { opacity: 0, x: '100%' },
    animate: { opacity: 1, x: 0, transition: TRANSITIONS.moderate },
    exit: { opacity: 0, x: '100%', transition: TRANSITIONS.fast },
  },
  drawerLeft: {
    initial: { opacity: 0, x: '-100%' },
    animate: { opacity: 1, x: 0, transition: TRANSITIONS.moderate },
    exit: { opacity: 0, x: '-100%', transition: TRANSITIONS.fast },
  },
  dropdown: {
    initial: { opacity: 0, y: -4, scale: 0.98 },
    animate: { opacity: 1, y: 0, scale: 1, transition: TRANSITIONS.fast },
    exit: { opacity: 0, y: -4, scale: 0.98, transition: TRANSITIONS.instant },
  },
  staggerContainer: {
    initial: { opacity: 0 },
    animate: {
      opacity: 1,
      transition: { staggerChildren: 0.035, delayChildren: 0.01 },
    },
    exit: { opacity: 0, transition: TRANSITIONS.instant },
  },
  staggerItem: {
    initial: { opacity: 0, y: 6 },
    animate: { opacity: 1, y: 0, transition: TRANSITIONS.fast },
    exit: { opacity: 0, transition: TRANSITIONS.instant },
  },
  collapse: {
    initial: { opacity: 0, height: 0, overflow: 'hidden' },
    animate: { opacity: 1, height: 'auto', overflow: 'visible', transition: TRANSITIONS.normal },
    exit: { opacity: 0, height: 0, overflow: 'hidden', transition: TRANSITIONS.fast },
  },
  pageTransition: {
    initial: { opacity: 0, y: 8 },
    animate: { opacity: 1, y: 0, transition: TRANSITIONS.normal },
    exit: { opacity: 0, transition: TRANSITIONS.instant },
  },
};
