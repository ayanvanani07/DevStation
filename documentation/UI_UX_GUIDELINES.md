# DevStation — UI/UX Guidelines

---

## 1. Visual Identity

DevStation uses a **dark monochrome** aesthetic focused on clarity, scanability, and zero visual noise.

### Color Tokens (`frontend/src/styles/tokens.css`)
- `--bg-primary: #09090B` (canvas background)
- `--bg-secondary: #111113` (sidebar and header chrome)
- `--surface-primary: #18181B` (cards and primary containers)
- `--surface-secondary: #202023` (active states, badges, hover surfaces)
- `--text-primary: #F4F4F5`
- `--text-secondary: #A1A1AA`
- `--text-muted: #71717A`
- `--border-primary: #27272A`
- `--border-secondary: #3F3F46`

### Typography
- **UI Text:** `Inter`, system sans-serif fallback (`14px` base).
- **Technical Data / Paths / PIDs / Versions:** `JetBrains Mono`, system monospace fallback.

---

## 2. Layout & Spacing

- **Sidebar:** `240px` expanded / `72px` collapsed (auto-collapses cleanly on smaller viewports).
- **Header:** `64px` height displaying active view title, concise description, live agent status indicator, and manual refresh trigger.
- **Content Container:** `max-width: 1600px`, `4px` spacing grid (`4px`, `8px`, `12px`, `16px`, `24px`), `8px–12px` border radii.

---

## 3. Strict Design Rules

- **No** gradients, glassmorphism, glow effects, or decorative fake charts.
- **No** simulated success states or placeholder operational metrics.
- Unimplemented modules (Phases 2–15) must clearly display `Planned · Not Implemented` and link back to Overview.
- Every network/IPC action must surface explicit loading, success, and actionable error/retry states.
