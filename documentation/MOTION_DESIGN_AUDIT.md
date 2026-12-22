# DevStation — Motion Design & Accessibility Audit

## 1. Current Animation State

- **Dependencies Present:** None (`motion`, `gsap`, `nprogress`, and `@lottiefiles/dotlottie-react` are not installed yet).
- **Existing Motion Implementation (`frontend/src/styles/global.css` & `AppShell.css`):**
  - Keyframes (`ds-page-enter`, `ds-section-enter`, `ds-card-cascade`, `ds-backdrop-fade`, `ds-modal-pop`, `ds-route-sweep`, `ds-shimmer`, `ds-spin`, `ds-pulse-ring`) are defined directly inside `global.css` with hardcoded timings (`220ms`–`420ms`).
  - Only `@media (prefers-reduced-motion: reduce)` exists globally; there is no application-level motion preference setting (`System Default | Reduced | Minimal | Balanced`).
- **Gaps Audited:**
  - Modals (`Modal.jsx` / `ConfirmDialog.jsx`) unmount immediately (`if (!open) return null`) with zero exit transition and no focus restoration.
  - Sidebar active highlight has no layout/spring transition (`layoutId`), and mobile viewports lack an animated navigation drawer.
  - Tabs (`AssistantNav`, `GitNavTabs`, `AutomationNav`, `MonitoringNav`) lack animated sliding active underlines.
  - Workflow step pipelines (`WorkflowBuilderPage`, `ExecutionsPage`) render flat lists without real-state edge transitions or animated running/completed/failed node indicators.
  - Public showcase / product experience does not have a dedicated lightweight GSAP + ScrollTrigger storytelling route separated from heavy dashboard runtime.

---

## 2. Target Motion Architecture

| Layer | Technology | Scope |
|---|---|---|
| **Primary App UI Engine** | `motion` (`motion/react`) | Route transitions, modal/drawer/dropdown presence, `Sidebar` spring active indicator, `Workflow` node state indicators, card/list stagger, collapsible accordions |
| **Public Website & Scroll Storytelling** | `gsap` + `ScrollTrigger` | Lazy-loaded `/showcase` website route hero timeline, scroll-triggered architecture walkthrough, feature demos & cleanup (`gsap.context()`) |
| **Rich Empty / Feedback Illustrations** | `@lottiefiles/dotlottie-react` (or lightweight JSON Lottie) | Lazy-loaded nonessential empty/onboarding states, connection feedback, AI thinking illustration |
| **Route Loading Indicator** | `nprogress` + styled bar | Triggered strictly on genuine Suspense/lazy route transitions & long-running requests (never faked) |
| **Micro-Interactions & Skeletons** | Plain CSS (`tokens.css` / `global.css`) | Button hover/press, focus rings, status pulse, shimmer skeletons, icon spins |

---

## 3. Centralized Motion System (`frontend/src/motion/`)

Create centralized presets (`durations.js`, `easings.js`, `springs.js`, `variants.js`, `transitions.js`, `reducedMotion.js`, `MotionContext.jsx`) and shared animated components (`AnimatedPage`, `AnimatedModal`, `AnimatedDrawer`, `AnimatedDropdown`, `AnimatedAccordion`, `AnimatedTabs`, `AnimatedList`, `AnimatedButton`, `TopProgressBar`, `ToastContainer`, `Skeleton`, `EmptyState`, `AnimatedCounter`).
