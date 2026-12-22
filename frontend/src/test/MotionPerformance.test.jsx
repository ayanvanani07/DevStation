import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { LoadingSkeleton } from '../components/ui/LoadingSkeleton';
import {
  AnimatedAccordion,
  AnimatedCounter,
  AnimatedDrawer,
  AnimatedDropdown,
  AnimatedModal,
  AnimatedPage,
  AnimatedTabs,
  DevStationMotionProvider,
  EmptyState,
  ProgressBar,
  ToastProvider,
  useMotionContext,
  useToast,
} from '../motion';
import { MOTION_STORAGE_KEY } from '../motion/reducedMotion';
import { ShowcasePage } from '../pages/Showcase/ShowcasePage';

function MotionModeHarness() {
  const { mode, effectiveReduced, setMode } = useMotionContext();
  const { pushToast } = useToast();
  return (
    <div>
      <span data-testid="motion-mode">{mode}</span>
      <span data-testid="motion-reduced">{String(effectiveReduced)}</span>
      <button type="button" onClick={() => setMode('reduced')}>
        Enable Reduced
      </button>
      <button type="button" onClick={() => setMode('balanced')}>
        Enable Balanced
      </button>
      <button
        type="button"
        onClick={() => pushToast({ title: 'Saved cleanly', message: 'Settings synced', variant: 'success' })}
      >
        Trigger Toast
      </button>
    </div>
  );
}

describe('DevStation Motion System, Accessibility & UI Primitives', () => {
  it('manages motion preferences and persists reduced-motion setting cleanly', () => {
    window.localStorage.removeItem(MOTION_STORAGE_KEY);
    render(
      <DevStationMotionProvider>
        <ToastProvider>
          <MotionModeHarness />
        </ToastProvider>
      </DevStationMotionProvider>
    );

    expect(screen.getByTestId('motion-mode')).toHaveTextContent('system');
    fireEvent.click(screen.getByRole('button', { name: /Enable Reduced/i }));
    expect(screen.getByTestId('motion-mode')).toHaveTextContent('reduced');
    expect(screen.getByTestId('motion-reduced')).toHaveTextContent('true');
    expect(document.documentElement.getAttribute('data-motion')).toBe('reduced');

    fireEvent.click(screen.getByRole('button', { name: /Trigger Toast/i }));
    expect(screen.getByText('Saved cleanly')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Enable Balanced/i }));
    expect(screen.getByTestId('motion-mode')).toHaveTextContent('balanced');
  });

  it('supports AnimatedModal open, Escape close, Drawer, Dropdown, Accordion, Tabs, Skeletons, Progress & EmptyState', async () => {
    const onClose = vi.fn();
    render(
      <MemoryRouter>
        <DevStationMotionProvider>
          <AnimatedPage>
            <AnimatedTabs items={[{ label: 'Tab One', to: '/', end: true }]} />
            <AnimatedModal open title="Confirm Build" onClose={onClose}>
              <p>Dialog body content</p>
            </AnimatedModal>
            <AnimatedDrawer open={false} title="Mobile Nav" onClose={vi.fn()}>
              <div>Drawer body</div>
            </AnimatedDrawer>
            <AnimatedDropdown trigger={<button type="button">Menu</button>}>
              <div>Menu Item A</div>
            </AnimatedDropdown>
            <AnimatedAccordion title="FAQ Entry" defaultOpen>
              <p>Accordion Answer</p>
            </AnimatedAccordion>
            <ProgressBar value={null} label="Scanning" />
            <AnimatedCounter value={42} suffix="%" />
            <EmptyState title="Nothing here" description="Clean state" />
            <LoadingSkeleton variant="timeline" count={2} label="Loading timeline" />
            <LoadingSkeleton variant="chart" count={4} label="Loading chart" />
            <LoadingSkeleton variant="workflow" count={2} label="Loading workflow" />
          </AnimatedPage>
        </DevStationMotionProvider>
      </MemoryRouter>
    );

    expect(screen.getByText('Dialog body content')).toBeInTheDocument();
    expect(screen.getByText('Accordion Answer')).toBeInTheDocument();
    expect(screen.getByText('Nothing here')).toBeInTheDocument();
    expect(screen.getByText('Loading timeline')).toBeInTheDocument();
    expect(screen.getByText('Loading chart')).toBeInTheDocument();
    expect(screen.getByText('Loading workflow')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Menu' }));
    expect(screen.getByText('Menu Item A')).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });

  it('renders ShowcasePage with GSAP ScrollTrigger context and cleans up on unmount', () => {
    const { unmount } = render(
      <MemoryRouter>
        <DevStationMotionProvider>
          <ShowcasePage />
        </DevStationMotionProvider>
      </MemoryRouter>
    );

    expect(screen.getByText(/Unified Engineering Workspace Without Cloud Lock-In/i)).toBeInTheDocument();
    expect(screen.getByText(/Architecture & Privacy Guarantees/i)).toBeInTheDocument();
    unmount();
  });
});
