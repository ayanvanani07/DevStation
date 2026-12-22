import { AnimatePresence, motion } from 'motion/react';
import { ChevronDown } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useMotionPreference } from '../hooks/useMotionPreference';
import { TRANSITIONS } from '../transitions';
import { MOTION_VARIANTS } from '../variants';
import './AnimatedPrimitives.css';

export function AnimatedDropdown({ trigger, children, align = 'right' }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const { resolve } = useMotionPreference();

  useEffect(() => {
    if (!open) return undefined;
    const onClickOutside = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onClickOutside);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onClickOutside);
      window.removeEventListener('keydown', onKey);
    };
  }, [open]);

  return (
    <div ref={wrapRef} className="ds-dropdown">
      <div onClick={() => setOpen((p) => !p)}>{trigger}</div>
      <AnimatePresence>
        {open && (
          <motion.div
            className={`ds-dropdown__menu ds-dropdown__menu--${align}`}
            variants={resolve(MOTION_VARIANTS.dropdown)}
            initial="initial"
            animate="animate"
            exit="exit"
            onClick={() => setOpen(false)}
          >
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AnimatedAccordion({ title, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);
  const { resolve } = useMotionPreference();
  const contentId = useId();

  return (
    <div className="ds-accordion">
      <button
        type="button"
        className="ds-accordion__trigger"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((p) => !p)}
      >
        <span>{title}</span>
        <ChevronDown
          size={15}
          className={`ds-accordion__chevron ${open ? 'is-open' : ''}`}
        />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={contentId}
            className="ds-accordion__panel"
            variants={resolve(MOTION_VARIANTS.collapse)}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="ds-accordion__body">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AnimatedTabs({ items, layoutGroup = 'ds-tabs', ariaLabel = 'Section navigation' }) {
  const { effectiveReduced } = useMotionPreference();

  return (
    <nav className="ds-tabs" aria-label={ariaLabel}>
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) => `ds-tab ds-tab--motion ${isActive ? 'is-active' : ''}`}
        >
          {({ isActive }) => (
            <>
              <span className="ds-tab__label">{item.label}</span>
              {isActive && !effectiveReduced && (
                <motion.span
                  layoutId={layoutGroup}
                  className="ds-tab__indicator"
                  transition={TRANSITIONS.springSnappy}
                />
              )}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}
