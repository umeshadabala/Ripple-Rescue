# DESIGN.md — Ripple-Rescue Design System & Visual Source of Truth

## 1. Google Stitch MCP Reference

- **Stitch Project**: `Ripple-Rescue` (`projects/5697592571627982396`)
- **Design System Asset**: `Ripple-Rescue Operational Design System` (`assets/15264610425903559560`)
- **Generated Desktop Screens**:
  1. **Emergency Operations Command Centre** (`projects/5697592571627982396/screens/2d61e0de89f44fa9af2bd8814fd01790`, 2560x2048)
  2. **Incident and Delivery Planning** (`projects/5697592571627982396/screens/35700ae9af914fd39838a27932775536`, 2560x2048)
  3. **AI Agent Network** (`projects/5697592571627982396/screens/63fab21084b541fbabd93c434b3ad0eb`, 2560x2048)

---

## 2. Aesthetic Principles

- **Design Language**: Precision operational SaaS inspired by Linear, Palantir, Vercel, Stripe Dashboard, and GitHub.
- **Strict Visual Constraints**:
  - **Zero gradients** — all backgrounds, cards, headers, and badges use flat, solid surfaces.
  - **Zero emojis** — use Lucide React vector icons (`14px`–`18px`) strictly where informative.
  - **Zero glassmorphism** — no frosted blur backdrops or floating pill cards.
  - **Crisp geometry** — `4px` (`rounded`) border radius everywhere; `1px` solid structural borders (`#232A3B`).
  - **Restrained motion** — subtle `150ms` color/border transitions; respects `prefers-reduced-motion`.
  - **High operational density** — compact padding, tabular monospace figures (`tabular-nums`), scannable tables, and a map-first geospatial hierarchy.

---

## 3. Color Tokens

| Token | Hex | Usage |
|---|---|---|
| `--bg-canvas` (`surface`) | `#0B0E14` | Primary application background |
| `--bg-surface-low` | `#0F131C` | Inset sub-panels, table zebra/section headers |
| `--bg-panel` (`surface-container`) | `#111622` | Sidebar, top bar, operational cards, table containers |
| `--bg-panel-elevated` (`surface-container-high`) | `#161C2A` | Table headers, active nav items, hover rows, secondary buttons |
| `--bg-panel-bright` | `#1E2638` | Hover state for interactive surfaces |
| `--border-subtle` (`outline-variant`) | `#232A3B` | Primary 1px structural dividers & card borders |
| `--border-strong` | `#334155` | Focus rings (non-accent), active input borders |
| `--text-primary` (`on-surface`) | `#E2E8F0` | Primary copy, KPI values, table primary cells |
| `--text-secondary` (`on-surface-variant`) | `#94A3B8` | Labels, metadata, secondary descriptions |
| `--text-muted` | `#64748B` | Captions, timestamps, coordinate tags |
| `--accent-primary` | `#EA580C` | Primary CTAs (`Run Simulation`, `Approve Proposal`), active nav left-bar, critical route highlight |
| `--accent-primary-hover` | `#C2410C` | Hover state for primary CTA |
| `--status-nominal` | `#16A34A` | Delivered, Available, Nominal agent state (`bg: rgba(22,163,74,0.14)`, `border: rgba(22,163,74,0.35)`) |
| `--status-warning` | `#D97706` | Pending Approval, Medium/High alert, Road Diversion (`bg: rgba(217,119,6,0.14)`, `border: rgba(217,119,6,0.35)`) |
| `--status-critical` | `#DC2626` | Critical Severity, Road Closure, Vehicle Breakdown, Shortage (`bg: rgba(220,38,38,0.14)`, `border: rgba(220,38,38,0.35)`) |
| `--status-info` | `#0284C7` | Approved, Dispatched, Route/Telemetry highlights (`bg: rgba(2,132,199,0.14)`, `border: rgba(2,132,199,0.35)`) |

---

## 4. Typography Tokens

- **UI / Sans**: `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
- **Data / Monospace**: `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace`
- **Scale**:
  - Top bar title: `14px` (`0.875rem`), `font-weight: 600`, `tracking-tight`
  - Section / Card headers: `11px`–`12px`, `font-weight: 600`, `uppercase`, `letter-spacing: 0.05em`
  - KPI Primary Value: `24px` (`1.5rem`), `JetBrains Mono`, `font-weight: 700`, `font-variant-numeric: tabular-nums`
  - Table cells & operational body: `12px`–`13px`
  - Coordinates, IDs, timestamps, badges: `10px`–`11px` `JetBrains Mono`

---

## 5. Layout Architecture

- **Persistent Shell**:
  - **Left Sidebar (`224px` / `w-56`)**: Brand mark (`RR` square badge + `Ripple-Rescue` + `VIJAYAWADA FLOOD SIM` tag), 6 navigation routes (`Command Centre`, `Live Incidents`, `Resource Inventory`, `Fleet Operations`, `Delivery Planning`, `AI Agent Network`), and bottom simulation status indicator + prototype safety disclaimer.
  - **Top Operational Toolbar (`48px` / `h-12`)**: Current view title, active scenario/weather telemetry pill, and global action buttons (`Refresh Weather`, `Reset Scenario`, `Run Simulation`).
  - **Main Viewport**: `overflow-y-auto`, `16px` (`p-4`) padding, `16px` (`gap-4`) grid spacing.
- **Screen-Specific Structure**:
  1. **Command Centre**: 5-column KPI strip -> 12-col split (8-col Interactive Leaflet Map + textual summary toggle; 4-col Live Agent Activity + Critical Alerts) -> 2-col bottom split (Delivery Queue + Deterministic Optimisation vs Nearest-Warehouse Baseline Comparison).
  2. **Live Incidents**: Summary metrics + Communities/Incidents operational table + Selected Incident detail inspector with priority score breakdown and configurable scoring weight controls.
  3. **Resource Inventory**: Warehouse depot cards + Stock Category Matrix (Available / Reserved / Dispatched / Shortage bars) + Reconciliation audit view.
  4. **Fleet Operations**: Fleet utilization metrics + Vehicle table (ID, type, location, capacity, status, assigned delivery) + Breakdown simulation / recovery toggle.
  5. **Delivery Planning**: Top split (Community Deficits + Fleet/Depot Constraints + Road Closure simulator) + Bottom split (Delivery Proposals table + Proposal Detail Inspector with Approve & Status Progression actions).
  6. **AI Agent Network**: 10-stage Orchestration Pipeline horizontal dependency flow + 3x2 Specialist Agent inspection cards + Chronological Event Timeline + Consolidated Operational Briefing panel (deterministic + optional Gemini summary).

---

## 6. Accessibility & Contrast Compliance

- All text meets WCAG AA contrast against `#0B0E14` and `#111622`.
- Status is never communicated by color alone: every status indicator includes explicit text (`NOMINAL`, `CRITICAL`, `PENDING APPROVAL`, `DISPATCHED`, `IN_TRANSIT`, `DELIVERED`, `DISABLED`).
- Keyboard focus uses a visible `2px` `#EA580C` outline (`focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#EA580C]`).
- Map data always includes an accessible tabular/textual summary view alongside Leaflet markers and routes.
