import { AnimatedModal } from '../../motion/components/AnimatedModal';

export function Modal({ open, title, subtitle, onClose, children, maxWidth = 600 }) {
  return (
    <AnimatedModal
      open={open}
      title={title}
      subtitle={subtitle}
      onClose={onClose}
      maxWidth={maxWidth}
    >
      {children}
    </AnimatedModal>
  );
}
