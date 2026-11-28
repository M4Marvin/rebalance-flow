# rebalance-flow — Frontend v2 Design

Complete redesign. Old React app (`frontend/src/App.tsx`, inline styles, recharts,
TanStack Query) is deleted at the end of this build, not adapted.

Sources synthesized: docs/API.md (contract), Effect UI docs/examples,
solid-glass (material), impeccable.style (Operate mode), emilkowalski/skills
(motion doctrine), Vercel web-interface-guidelines (hard rules).

---

## 1. Stack

| Layer | Choice | Why |
|---|---|---|
| Framework | **Effect UI** (`@effect/ui`, `@effect/ui-kit`, `@effect/ui-devtools`) | User-selected; Elm-architecture components on Effect v4; zero runtime deps; built-in Query cache, typed routing, DevTools, play/story/scene tests |
| Build | Vite `vanilla-ts` template | Official Effect UI scaffold |
| Styling | **Tailwind CSS v4** (`@tailwindcss/vite`) + `styles.css` token/component layer | Exactly what the official examples do; v4 scans class strings in `.ts` with no config |
| Fonts | `@fontsource-variable/geist` + `@fontsource-variable/geist-mono` (user choice; solid-glass pairing, OFL) | UI + data/mono (see §4) |
| Charts | **Hand-rolled SVG** via the `h.svg*` builder | recharts is React-only; charts are simple (line/area/bars); SVG = crisp, styleable, testable |
| Motion | **CSS transitions/animations only** | framer-motion is React-only; the motion doctrine prescribes CSS transitions anyway (interruptible, sub-300ms) |
| Install | pkg.pr.new snapshots, **pinned short SHA** (same SHA for all `@effect/*` packages in one command) | Public preview; not on npm; volatile |

TS config requirements (hard): `strict`, `exactOptionalPropertyTypes`; repo
baseline also uses `verbatimModuleSyntax`, `rewriteRelativeImportExtensions`,
`erasableSyntaxOnly`, ES2022, NodeNext.

Mount: client-only `BrowserHost.mount(...)` + `DevTools.layer()` (dev). SSR is
addable later (`htmlServer` plugin) without touching components — the launch
example demonstrates it — but a same-origin API dashboard has no SSR need.

## 2. App structure

```
frontend/
  index.html  vite.config.ts  package.json  tsconfig.json
  src/
    main.ts                  # mount + Layers (FetchHttpClient, DevTools, queries)
    routes.ts                # AppRoute = Estimate(/) | Candidates | Events | System
    App.ts                   # root: nav shell + route switch (fragments per page)
    api/Backend.ts           # typed fetch service for the 7 endpoints (Schema-coded)
    queries/                 # CandidatesQ, EventsQ, RunsQ, BenchmarksQ, HealthQ
    domain/                  # Schema types mirroring docs/API.md (Estimate, Candidate,
                             #   Event, Run, Bench, Health, QcNote)
    components/              # design-system pieces (§6)
    pages/                   # EstimatePage, CandidatesPage, EventsPage, SystemPage
    styles.css               # tokens + @layer components (kit.css for headless parts)
```

Routing typed with `Route.union`, search params in URL where they carry state
(impeccable/Vercel rule: URL reflects state; deep-link the estimate form inputs).

## 3. Material — dark glass, designed explicitly (not inverted)

Dark-first (financial terminal use scene). Tokens in `@theme`, overridable under
`prefers-color-scheme` later. Derived from solid-glass's material, tuned per
impeccable's Operate rules: **no glowing accents, no gradient text, no halos**.
Elevation = thickness (opacity), never glow.

```css
@theme {
  --color-*: initial;  /* reset TW defaults */

  /* surfaces — thickness = opacity */
  --color-background: oklch(16% 0 0);            /* page */
  --color-chrome: oklch(13.5% 0 0);              /* 2nd neutral layer: nav/rail */
  --color-panel:   oklch(100% 0 0 / 4.5%);       /* thinnest pane + blur 26px */
  --color-card:    oklch(31% 0 0 / 46%);         /* mid pane + blur 26px */
  --color-popover: oklch(22% 0 0 / 96%);         /* thickest: menus, dialogs */

  /* text — tinted from surface hue, never pure gray-on-color */
  --color-foreground: oklch(98.5% 0 0);
  --color-muted-foreground: oklch(66% 0 0);
  --color-faint: oklch(52% 0 0);                 /* hairlines, tick labels */

  /* lines */
  --color-border: oklch(100% 0 0 / 11%);

  /* accent + semantics — accent for primary action/selection/state ONLY */
  --color-accent:   oklch(78% 0.13 166);         /* teal-green (solid-glass brand) */
  --color-positive: oklch(74% 0.16 152);
  --color-negative: oklch(70% 0.19 22);
  --color-warning:  oklch(77% 0.15 62);          /* degraded / QC flags */

  /* charts drawn in greys; hue only marks the focused/focused line */
  --color-chart-1..5: greys from 94% down to 44%;

  --font-sans: "Geist Variable", ui-sans-serif, system-ui, sans-serif;
  --font-mono: "Geist Mono Variable", ui-monospace, monospace;
  --text-control: 14px;   --text-control--line-height: 1.4;   /* dense but ≥14px */
  --text-code: 12.5px;    --text-code--line-height: 1.7;
  --spacing: 4px;                                /* 4px base (impeccable) */
  --radius-lg: 14px;      --radius-md: 11px;     /* pane vs control (solid-glass) */
  --ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
}

:root { color-scheme: dark; }
```

### The pane (glass recipe, from solid-glass — finish lives at the edge)

```css
.pane {
  background-color: var(--color-card);
  backdrop-filter: blur(26px);
  border-width: 0;
  box-shadow:
    inset 0 1px 0 oklch(100% 0 0 / 16%),   /* rim: line of light on top */
    inset 0 0 0 1px oklch(100% 0 0 / 4%),  /* inner: edge thickness */
    0 0 0 1px oklch(100% 0 0 / 6%),        /* hairline round the outside */
    0 1px 2px oklch(0% 0 0 / 10%),         /* contact shadow */
    0 12px 32px -14px oklch(0% 0 0 / 60%); /* shade below */
}
```

Never a gradient across a pane's face. Hover/selected/pressed = the same small
clear-glass state (`white / 7%`), not a color change.

## 4. Typography & data correctness

- One sans (Inter) for UI; JetBrains Mono **for data**: all numbers, tickers,
  dates, run ids — this is monospace *for actual data* (impeccable permits; only
  "monospace as costume" is banned).
- `font-variant-numeric: tabular-nums` on every number (named failure otherwise).
- All formatting via `Intl.NumberFormat` / `Intl.DateTimeFormat`; null renders as
  "—" (never invented); **never truncate numbers, amounts, dates** (impeccable +
  break-ui rule); company names truncate with `min-w-0`.
- Dark-surface compensation: +line-height, +tracking, weight steps where needed.
- Curly quotes, "…" for loading text, `&nbsp;` between value+unit.
- Theme the browser defaults: selection color, scrollbars (6px thumb), focus
  rings, caret — "the cheapest signal that a page was built."

## 5. Motion doctrine (dashboards = Operate: crisp and fast)

- **Frequency gate:** nav/tabs/table interactions: no animation. This dashboard
  is viewed dozens of times a day — entrance choreography on load: **none**
  (impeccable: "product loads into a task; users don't watch it load").
- Allowed motion, 150–250ms, `--ease-out-expo`, `transform`/`opacity` only,
  never `transition: all`, exits faster than entrances, all interrupted safely:
  1. Press feedback: `scale(0.97)` on `:active` (100–160ms).
  2. Command-running indication: shimmer on the active status text ("motion
     means running", solid-glass) — static when idle.
  3. Popover/select entrance: from `scale(0.96)+fade`, origin at trigger.
  4. Toasts: enter/exit same edge, 400ms ease, CSS transitions.
- Charts: **no draw-on-mount, no count-up numbers** (explicit rejections in the
  motion doctrine). Numbers update statically; hover states on chart points are
  color-only.
- `prefers-reduced-motion: reduce` → drop movement, keep opacity/status color.

## 6. Pages (mapped to docs/API.md)

Global shell: left rail (user-selected) (`--color-chrome`) with 4 items + health
dot at the bottom (polls `/api/health`, Query `staleTime` + refetch on focus).
Content area max ~1200px, 24px gutters. Every page: squint-test hierarchy — one
primary element, 2–3 secondary, rest muted.

### Estimate — `/` (POST /api/flows/estimate)
The core tool. Layout: form pane left, results right (desktop), stacked on mobile.
- Form: `NumberField` (kit) for price, market cap, free float %, 30-day ADV
  shares; collapsible "assumptions" (Popover/Collapsible) for tracking AUM,
  index float mcap, override weight — defaults 7000 / 48000 / null.
- Results: metric row (days of ADV **primary**, passive $ demand, implied
  weight, % of float, shares to buy) — not a "hero metric template": the row is
  the answer, labeled, with the input assumptions restated beneath (honesty).
- Sensitivity ladder: 7 horizontal bars (10→100% float), greys, hover/selected
  = accent; value labels mono; the row matching the chosen float marked.
- All state in URL search params (`?price=…&cap=…`) → shareable, back-friendly.
- Errors: 422 → inline field errors (kit Form/Field), draft preserved.

### Candidates — `/candidates` (GET /api/candidates?index=sp500)
- Table: ticker, company, implied weight, passive $ demand, days of ADV;
  right-aligned mono numerics, sortable headers (kit ListNavigation/Toolbar).
- "assumed 50%" Badge where `assumed_free_float_pct` was used (stated
  assumption, never hidden) — links to Estimate prefilled from the row.
- Empty state teaches: "No non-members clear the $20.5B / $50M ADV band today."

### Events — `/events` (GET /api/events/historical)
- Event list (accordion or master-detail): ticker + company + ADD badge +
  effective date; `announce_date` renders "—" with a tooltip explaining it is
  not a public fact (honesty made visible); `est_passive_days_adv` same.
- Drift chart: 21-point SVG line of `cum_return_pct` over trading days
  -10..+10; zero line, effective-date marker at 0; grey line, hover point =
  accent + mono readout; toggle to `vol_ratio`. No animation on draw.
- DELL/ERIE show the corrected 2024-09-23 date.

### System — `/system` (health + POST /api/ingest + status + benchmarks)
- Health card: status, db, instruments, last run id; degraded = warning tint.
- "Run ingest" (primary action, accent) → POST /api/ingest via Command;
  button shimmer while running; toast on completion; counters shown **split**
  (instruments / bars / events) + source.
- Latest run QC notes: `code` badges (`float_unknown`, `earnings_unknown`, …)
  + detail text — the structured contract made visible.
- Runs table (15): run id (mono, truncated), started, duration, counters, status.
- Benchmarks table: query, exec ms, planning ms, rows, scan/index.

## 7. Component inventory

Custom (built on the pane material): `Pane`, `Metric`, `DataTable`,
`DriftChart`/`LadderChart` (SVG), `Badge`, `QcNote`, `StatusDot`, `EmptyState`,
`FieldError`, `Skeleton` (shimmer only while actually loading >300ms — no
spinner flash on fast fetches).
Kit (headless, styled in kit.css): Button, Input, NumberField, Collapsible,
Popover, Tooltip, Dialog, Toast, Tabs, Toolbar, Separator, ScrollArea,
Select/Switch, VirtualList (if tables grow), NavigationLinks.

## 8. Accessibility & hard rules (from Vercel guidelines — enforced at review)

- Labels on every control; `aria-label` on icon-only buttons; focus-visible
  rings everywhere (1px offset line, never `outline-none` bare); `:focus-within`
  for compound controls; skip link; h1→h2 hierarchy; `aria-live="polite"` for
  toasts and ingest results; semantic `<table>`/`<button>`; touch targets ≥44px;
  `touch-action: manipulation`; `color-scheme: dark` + `theme-color` meta;
  hover gated `@media (hover: hover) and (pointer: fine)`; contrast: body
  4.5:1, controls/icons 3:1 (muted-foreground at 66% on 16% bg passes).

## 9. Build plan (each phase gated by `pnpm build` + tests green)

1. **Scaffold:** vanilla-ts Vite app, pinned `@effect/*` SHA, Tailwind v4,
   tokens + pane material, `App` shell with rail + typed routes, DevTools.
2. **Estimate page:** Backend service + Estimate wiring, form, results,
   sensitivity ladder, URL params.
3. **Candidates + Events:** tables + badges + SVG drift chart.
4. **System:** health, ingest Command + toasts, QC notes, runs, benchmarks.
5. **Polish:** a11y audit vs guideline list, reduced-motion, worst-case data
   (0, negatives, huge $, null fields), 320px + 200% zoom checks.
6. **Cutover:** build `dist/` served by `flow.main:app` static mount; delete
   old React frontend.

Volatility note: Effect UI is a 2-week-old public preview (~281 commits);
pin one SHA; expect API churn — component code is isolated in pages/components,
tokens and CSS are unaffected by framework changes.
