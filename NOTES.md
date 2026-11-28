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

## Next step
Cutover: container entrypoint flow.main:app (deploy/), regenerate/adjust FE types
(qc_notes structured, announce_date nullable, split run counters), then delete old
backend/app + old tests.

## Commits
- 118b602 tests: split DB-free suites (math, derive) from DB-gated API tests
- e027dfc flow: greenfield backend alongside app/ - layered, honest, parity-proven
