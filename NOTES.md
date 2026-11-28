# rebalance-flow — refactor notes

## Goal
Rebuild the backend cleanly (frontend later): small pure blocks, thin I/O layer, honest data.

## Verdict on current code (as of 2026-11-28)
- Stack: FastAPI + psycopg3/Postgres, seed-driven ingest, React SPA. Product is coherent.
- Math engine (math_engine.py) is pure and fine — keep.
- Rot is in I/O/transport layer.

## Ranked issues
1. main.py god-module (routes + SQL + schemas + bootstrap + static mount)
2. `except Exception: pass` in _bootstrap → silently dead-but-"healthy" app
3. Honesty bug: ingest.py:48 hardcodes `ttm_net_income_positive: True` (docstring claims no invented data); screen filters on it
4. Duplicate truth: seed JSON has date_added but ingest uses hardcoded SP500_ADDITIONS
5. SQL stringly-typed in routes/ingest; upsert column list duplicated
6. rows_upserted conflates instruments + bars
7. Per-row instrument upsert loop (bars already use executemany)
8. QC notes are unstructured strings in JSONB
9. drift_series day_offset = calendar days, not trading days
10. on_event deprecated; no logging of run_id; tests need live Postgres even for pure math

## Target structure
backend/app: config.py, db.py (+ schema.sql), schemas.py, repository.py (all SQL, thin),
math_engine.py (keep), ingest/{derive.py (pure), service.py}, routes/{health,candidates,flows,events,pipeline,benchmarks}.py, main.py (assembly, lifespan, no bare except)

## Fix order
1. Split tests: test_math + test_derive DB-free; DB tests skip w/o DSN
2. ttm_net_income_positive → nullable, surfaced as assumption
3. Use seed date_added; delete SP500_ADDITIONS
4. repository.py + bulk upserts + split row counters
5. config/schemas/routers + lifespan + remove bare except
6. Structured QC notes; trading-day offsets
7. (later) FE types from OpenAPI

## Verification status
- Baseline: 12 passed (old suite, needs Postgres).
- Step 1 DONE: tests split into test_math.py (7 pure) + test_derive.py (8 pure, incl.
  new coverage: override_weight, empty bars, ADV window, QC paths, drift base/vol)
  + test_app.py (DB-gated via socket check, pytestmark skipif).
- Full: 22 passed with Postgres; dead DSN: 14 passed, 8 skipped. Command:
  `cd backend && .venv/bin/python -m pytest tests/ -q`
- Known behavior pinned by test: drift day_offset is calendar days (to fix to
  trading days in flow package).

## Decisions
- Stack: keep FastAPI + Postgres (user).
- Approach: greenfield package `backend/flow/` alongside `backend/app/`; cut over
  when parity proven; then delete old app.
- Structure (flat, simplest blocks): config.py, db.py + schema.sql, models.py,
  schemas.py, math.py (copied pure), derive.py (pure), pipeline.py (orchestration),
  repository.py (all SQL), api.py (thin routes), main.py (assembly, lifespan).

## Next step
Build flow/ skeleton: config + db + schema.sql + repository first.

## Progress (greenfield build)
DONE — backend/flow/ complete and all 49 tests pass:
- config.py (env, seed path, domain defaults), db.py (pool + tx + schema.sql)
- schema.sql: additive migrations (pipeline_runs split counts; ttm_net_income_positive now NULLABLE — honesty)
- math.py (pure; parity-proven vs old), derive.py (pure; structured QcNote{ticker,code,detail};
  drift day_offset now TRADING days)
- repository.py: ALL SQL; bulk upserts; clear_add_events() reconciliation
- pipeline.py: orchestration; events keyed off seed's date_added (single source of truth);
  announce_date stays NULL (not a public fact); rows_upserted split into 3 counters
- api.py (thin routes, zero SQL), main.py (create_app, lifespan bootstrap, close_pool,
  no bare except - logs degraded state), benchmarks.py
- Tests: test_flow_parity.py (math old==new pure), test_flow_derive.py (pure),
  test_flow_api.py (DB-gated: contract + old-vs-new endpoint parity with the one
  DESIGNED difference - unknown earnings stay in screen)

## DATA BUG FOUND
Old app's hardcoded SP500_ADDITIONS shipped WRONG dates: DELL/ERIE effective
2024-12-23; Wikipedia truth (seed date_added) says 2024-09-23 (announced 2024-09-06
with PLTR). flow now corrects this; events reconcile (clear + re-derive each run).

## Verification
- Full suite: `cd backend && .venv/bin/python -m pytest tests/ -q` -> 49 passed.
- Remaining pytest shutdown noise = old app's pool (dies with cutover).

# Frontend rebuild — research (Nov 28 2026)

## Stack decision (user-confirmed)
- Framework: **Effect UI** (https://ui.effect.website) — Effect-TS's new Elm-architecture
  frontend framework, public preview Nov 26 2026. NOT React. `@effect/ui` +
  `@effect/ui-kit` (51 headless modules, covers all of Base UI + Calendar/DatePicker/
  VirtualList...). Zero third-party runtime deps. Snapshot installs via pkg.pr.new.
  Components = Model/Messages/update/view, typed with Schema. Built-in: Query cache
  (staleTime/debounce/polling/invalidation), Providers (shared state), typed routing,
  DevTools (timeline, time travel, MCP), play/story/scene tests, SSR via
  `HtmlServerVite.plugin`. Host-based rendering: `Html.component` from `@effect/ui/html`.
- Styling: **Tailwind CSS v4** (user choice).
- Motion: user picked Framer Motion — but it's React-only. Effect UI is not React,
  so motion will be **CSS transitions/animations** (aligns with the motion doctrine
  below anyway: sub-300ms, transform/opacity only, ease-out).
- Backend contract: docs/API.md is the source of truth. 7 endpoints.

## Research findings (5 sources)
1. **Vercel web-design-guidelines** (agent-skills repo, MIT): 100+ rules — a11y
   (labels, aria, focus-visible), forms, animation (reduced-motion, transform/opacity
   only, never transition:all), typography (…, curly quotes, tabular-nums, nbsp),
   content overflow (truncate/min-w-0), images, perf, URL-reflects-state, dark mode
   (color-scheme: dark, theme-color), Intl.NumberFormat/DateTimeFormat, anti-pattern list.
2. **solid-glass** (MIT, React19+TW4+shadcn skin): the material spec we can port to TW4:
   - Finish is at the EDGE: rim (top line of light) + inner hairline + edge hairline +
     shade below; never gradient across the face.
   - Thickness = opacity: panel(4.5%) < card(46%) < popover(96%) dark; blur 26px dark
     (neutral, no saturate), 14px controls.
   - Dark tokens: background oklch(0.16 0 0), foreground 0.985, border white/11%,
     rim white/16%, inner white/4%, edge white/6%, shade black/60%.
   - radius 14px panes / 11.2px controls; charts in greys; hue reserved for status
     (running=grey shimmer, done=blue, warn=amber); "motion means running".
   - Pane box-shadow recipe (verbatim in report): inset 0 1px 0 rim, inset 0 0 0 1px
     inner, 0 0 0 1px edge, 0 1px 2px contact, 0 12px 32px -14px shade.
3. **aiforui skills (emilkowalski/skills, MIT)** — motion doctrine for dashboards:
   - Frequency gate: 100+/day surfaces = NO animation; dashboards = "crisp and fast".
   - Purpose gate: can't name it, don't build it. Charts: never redraw-on-mount.
   - Numbers: tabular-nums; tick old→new only on real change; Intl.NumberFormat.
   - Easing tokens: ease-out cubic-bezier(0.23,1,0.32,1) entrances; ease-in-out
     (0.77,0,0.175,1) on-screen; never ease-in; durations 100–250ms, <300ms always.
   - Press: scale(0.97) :active. Tooltips: first delayed, subsequent instant.
   - Data: never truncate numbers/dates; min-w-0; flex-shrink-0; worst-case fixtures.
4. **impeccable.style (Apache 2.0)** — dashboard = **Operate** mode:
   - Scanability + standard controls over expression; density is a granted permission.
   - One family (or sans+mono for data), fixed rem scale, ratio 1.125–1.2.
   - Dark mode designed explicitly, not inverted: elevation = lighter surfaces, never
     glows. NO glowing accents (named slop pattern), no purple-gradient AI palette.
   - Accent only for primary action/selection/state. Second neutral layer for chrome.
   - Spacing: 4px base, tight groups + generous separation, more space above headings.
   - Squint test: 1 primary, 2–3 secondary, rest muted. No nested cards.
   - Theme browser defaults (selection, scrollbar, focus rings, tabular numerals).
   - Craft floor: body 16px, headings max 6rem, tracking ≥ -0.04em, text-wrap balance.
5. **reactbits.dev (MIT+CommonsClause, REACT-only)**: concepts we port manually:
   Spotlight Card (cursor-following light), Counter (odometer digits), Particles/
   DotGrid/RippleGrid backgrounds (raw WebGL2, zero deps — could port the canvas code
   as plain TS), Glass Surface. None usable as React components under Effect UI.

## Phase log (frontend v2 build)
- Design: docs/DESIGN.md (user-confirmed: left rail, Geist+Geist Mono, Tailwind v4,
  Effect UI). React Bits/framer-motion/recharts unusable (React-only) — techniques
  ported (spotlight card CSS, SVG charts, CSS motion).
- Phase 1 DONE + verified in browser (browse relay tab 2043848357, vite :5173,
  flow backend uvicorn :8720, dev proxy configured):
  frontend-next/ scaffold — pinned @effect/* @ce02e79, effect 4.1.7, TS strict+
  exactOptionalPropertyTypes; routes (/,/candidates,/events,/system + catch-all);
  App rail shell (brand, nav w/ aria-current, health dot reading HealthQ);
  domain/Types.ts (full API contract schemas); api/Backend.ts (fetch+decode service);
  placeholder pages. Browser: routes switch, URL syncs, health query live, no errors.
- effect v4 API learnings: Schema.Literals([...]), Schema.Union([...]),
  Schema.NullOr(x), Schema.Schema<A> single-param, Schema.Codec<A, unknown, never,
  never> for no-service decode, Schema.decodeUnknownSync, queries need `args`
  (use () => ({}) for argless), imports map needs "#pages/*".
- Node 22.20 installed at ~/.local/opt/node-v22.20.0-linux-x64 (not on PATH;
  export PATH=...:$PATH per shell).
- Gate: tsc --noEmit exit 0; vite build exit 0; backend pytest 49 passed.
- Phase 2 DONE + verified live: Estimate page — form state lives in the URL
  (patchSearch per commit, drafts only for in-progress typing), EstimateQ
  (debounce 300ms, args from route), metric row + sensitivity ladder + honest
  assumptions line; 422 surfaces the exact pydantic message; shimmer only
  while waiting; recompute verified (float 12→30 → 1.4→3.5 days); values match
  docs/API.md exactly ($1,749,562,609; 6,998,250 shares). Console clean.
- effect v4 API learnings (phase 2): NumberFormat needs .format() wrappers,
  .key() takes strings, main.ts DevTools layer cast `as Layer.Layer<never>`,
  Tailwind: after `--color-*: initial` reset, `bg-white/5` is unknown — use
  explicit oklch values.
- Phase 3 DONE + verified live: Candidates table (sortable headers with
  aria-sort, mono tabular numerics, honest assumption note) and Events
  (master-detail, ADD badges, facts row with — for announce/est-flow,
  SVG drift chart: grey line, dashed zero + effective markers, hover readout
  via hit rects + mouseenter (SVG events whitelist has no pointerenter),
  cum/vol segmented toggle). Values match docs/API.md (ARM 0.1787% /
  $12,508,742,180 / 12.95). Console clean.
- effect v4 API learnings (phase 3): SVG attr values must be strings;
  .attr() takes strings only (aria-pressed needs String()); chartView helper
  typed `Html.H<Msg>` from @effect/ui/html; Layer.provide with a 3-element
  array including DevTools.layer() infers an `any` channel — split into two
  .pipe(Layer.provide([...]), Layer.provide(devtools)) calls.
- Phase 4 DONE + verified live: System page — health card (dot+status+db+count),
  Run ingest via Command.Service with invalidates [RunsTag, HealthTag] (button
  disabled + "Running ingest…" shimmer while queued; result card with split
  counters; runs table refetched via invalidation — verified newest row changed),
  QC counts, 15-run table, benchmarks table with real EXPLAIN data.
- DATA BUG #2 caught by the typed frontend: legacy v1 pipeline_runs rows with
  prose-string qc_notes violate the v2 contract → flow/schema.sql now deletes
  v1-era run rows on every bootstrap (verified: all remaining runs structured).
- effect v4 API learnings (phase 4): Query.Tag("name") + tags: [tag] on
  Query.Service; Command.Service { args, success: Msg, mode: "queue",
  invalidates: () => [tag] }, run via $.evolve(...).run(Cmd.make()); kit Toast
  needs a ToastProvider wrapping the app body (deferred to polish).
- Story visuals added (user: "normal people must understand"): plain-English
  summary line; day-chunks bar (each block = one day of ADV dollars, partial
  block for the fraction, fixed 22px widths so chunks stay discrete); index
  slice bar with STATED axis ("bar spans 1%") — never inflate silently; drift
  chart legend. DevTools layer now dev-only; REBALANCE_FRONTEND_DIST env;
  tailscale URL https://hetzner-vps.taile20745.ts.net:8456/ serves the prod
  build via flow.main:app on :8721 (dev vite on :5173 for iteration).

## Cutover — DONE (Nov 28 2026)
- Dockerfile: frontend-next build stage (npm ci resolves pkg.pr.new pinned deps),
  CMD uvicorn flow.main:app, SPA dist copied to /app/frontend/dist (container
  layout path flow.main resolves). Committed + pushed (b3e7403), pulled into
  /home/marv/apps/rebalance-code, image rebuilt, container recreated.
- Prod DB (rebalance-db container, DSN rebalance-db:5432): migrations ran;
  v1 prose-note runs deleted by the schema cleanup (runs: 0); first refresh
  executed → 8 instruments / 7675 bars / 6 events; events self-corrected
  (DELL/ERIE 2024-12-23 → 2024-09-23; announce dates null).
- Public: https://rebalance.m4marvin.com serving flow + new SPA, health OK,
  container healthcheck healthy (swapdock gate passes).
- Old backend/app still in repo pending deletion (after observation period).
- Tailscale dev mirror https://hetzner-vps.taile20745.ts.net:8456/ still serves
  a locally built dist via uvicorn :8721; dev vite :5173.

## Next step
Delete old backend/app + old React frontend/ + old tests after an observation
period; keep NOTES.md updated.

## Inkling (writing tool)
User: my copy reads AI-sloppy; all UI copy now written by Inkling 2 Mini on
beast (26B NVFP4, OpenAI-compatible at http://100.105.177.97:8090/v1, no auth,
tailnet-only, single slot — never parallel calls; sleeps after 30min idle).
Workflow: curl /v1/chat/completions with the copy inventory + voice rules
(plain English, short sentences, no em-dash punctuation, no jargon without
gloss, no marketing), then curate and verify facts before applying (it
mislabeled the drift chart line as "Price" — fixed to "Return since day −10").
Voice now: "Forced buy estimate", "Run refresh", "Past additions", "Days of
normal trading", float glossed as "shares the public can trade".

## Commits
- 118b602 tests: split DB-free suites (math, derive) from DB-gated API tests
- e027dfc flow: greenfield backend alongside app/ - layered, honest, parity-proven
