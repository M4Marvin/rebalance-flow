# rebalance-flow API

Backend: `backend/flow` (FastAPI). Machine-readable contract: OpenAPI JSON at
`/openapi.json`, interactive docs at `/docs` when the app runs.

- Base path: `/api`
- Content type: JSON
- Validation failures return `422` with a FastAPI/pydantic error body.
- Unknown-earnings policy: `ttm_net_income_positive` is nullable. Unknown
  (`null`) earnings never disqualify a candidate; only a real `false` does.
- Nothing in this API invents data. Fields that are not public facts are
  `null` and labelled as user-input or assumptions in the response.

---

## GET /api/health

Liveness + database reachability. The deploy healthcheck hits this.

```json
{
  "status": "ok",          // "ok" | "degraded"
  "db": "ok",              // "ok" | "error"
  "instruments": 19,       // null when degraded
  "last_run_id": "0f…"     // latest pipeline run id, null when none
}
```

`200` in both states. `status: "degraded"` means the process is up but the
database is unreachable (or bootstrap failed); it is logged, never swallowed.

## POST /api/ingest

Runs one ingest pass over the bundled seed (`backend/data/seed_public.json`):
derive price/ADV/market-cap, QC, upsert, reconcile events, record the run.
Idempotent: row counts do not change between runs over the same seed.

```json
{
  "run_id": "0f…",
  "instruments_upserted": 19,
  "bars_upserted": 4419,
  "events_upserted": 6,
  "qc_passed": 57,
  "qc_flagged": 76,
  "qc_notes": [
    { "ticker": "ABNB", "code": "float_unknown", "detail": "free float unknown from public sources (user input)" }
  ],
  "status": "warn"         // "ok" (no flags) | "warn" (any flag)
}
```

Stable note `code`s: `no_price`, `no_shares`, `float_unknown`,
`earnings_unknown`, `price_jump`, `negative_volume` (and `*_ok` passes).

## GET /api/candidates?index=sp500

Screens non-S&P-500 instruments in the public eligibility band
(cap >= $20.5B, dollar-ADV >= $50M, positive-or-unknown earnings) and ranks by
flow impact. `index` must be `sp500` (else `400`). Example is the real
output against the current seed (one screenable non-member today):

```json
{ "candidates": [
  { "ticker": "ARM",
    "assumed_free_float_pct": 50.0,      // real float is unknown; stated assumption
    "implied_weight_pct": 0.17869631686226556,
    "passive_dollar_demand_usd": 12508742180.35859,
    "days_of_adv": 12.95456799797876 }
]}
```

## POST /api/flows/estimate

Estimates the passive demand one full index inclusion creates for one stock,
plus a sensitivity ladder across free-float levels.

Request (all fields validated; unknown earnings irrelevant here):

```json
{
  "price_usd": 250.0,                // > 0
  "total_market_cap_bn": 100.0,      // > 0
  "free_float_pct": 12.0,            // (0, 100]
  "tracking_aum_bn": 7000.0,         // > 0, default 7000
  "index_total_float_mcap_bn": 48000.0,  // > 0, default 48000
  "adv_30d_shares": 5000000,         // > 0
  "override_weight_pct": null        // (0, 100] or null
}
```

(`sensitivity` always has 7 steps: 10/15/20/30/50/75/100% float. Example rows
are computed for the request above; abbreviated to first and last step.)

Response (exact output of `flow.math` for the request above; sensitivity
abbreviated to first and last of the 7 steps: 10/15/20/30/50/75/100% float):

```json
{
  "estimate": {
    "float_mcap_bn": 12.0,
    "free_float_shares": 48000000.0,
    "implied_weight_pct": 0.024993751562109475,
    "passive_dollar_demand_usd": 1749562609.3476632,
    "passive_shares_to_buy": 6998250.4373906525,
    "days_of_adv": 1.3996500874781306,
    "pct_of_free_float": 14.579688411230526
  },
  "sensitivity": [
    { "free_float_pct": 10.0, "days_of_adv": 1.166423661737138, "passive_dollar_demand_usd": 1458029577.1714225 },
    { "free_float_pct": 100.0, "days_of_adv": 11.642411642411641, "passive_dollar_demand_usd": 14553014553.014553 }
  ]
}
```

## GET /api/events/historical

Real S&P 500 inclusion events derived from Wikipedia membership dates.
Effective dates are the source-of-truth `date_added`; **`announce_date` is
always `null`** (announcement dates are not a public-API fact — the old
hardcoded values were wrong and were removed).
`est_passive_days_adv` is always `null` by design (never invent flow numbers).
`drift_series` spans exactly trading days `-10..+10` around the effective date
(weekends and holidays do not distort the axis).

```json
{ "events": [
  { "id": 1,
    "ticker": "PLTR",
    "company_name": "Palantir Technologies Inc",
    "action": "ADD",
    "announce_date": null,
    "effective_date": "2024-09-23",
    "est_passive_days_adv": null,
    "drift_series": [
      { "day_offset": -10, "cum_return_pct": 0.0, "vol_ratio": 1.02 },
      { "day_offset": 0,   "cum_return_pct": 4.1, "vol_ratio": 3.5 },
      { "day_offset": 10,  "cum_return_pct": -2.7, "vol_ratio": 1.4 }
    ] }
]}
```

## GET /api/pipeline/status

Last 15 ingest runs, newest first. The row counter is split by kind
(`rows_upserted` = instruments + bars + events).

```json
{ "runs": [
  { "run_id": "0f…",
    "started_at": "2026-11-28T20:14:00.123Z",
    "finished_at": "2026-11-28T20:14:00.480Z",
    "source": "seed_public.json",
    "instruments_upserted": 19,
    "bars_upserted": 4419,
    "events_upserted": 6,
    "rows_upserted": 4444,
    "qc_passed": 57,
    "qc_flagged": 76,
    "qc_notes": [ { "ticker": "ABNB", "code": "float_unknown", "detail": "…" } ],
    "duration_ms": 357.0,
    "status": "warn" }
]}
```

## GET /api/benchmarks

`EXPLAIN (ANALYZE, FORMAT JSON)` timings for three real queries.

```json
{ "benchmarks": [
  { "query": "candidate_screen",
    "execution_time_ms": 0.12,
    "planning_time_ms": 0.31,
    "rows_returned": 9,
    "scan": "Seq Scan",
    "index_used": "seq scan" }
]}
```

`query` is one of `candidate_screen`, `latest_bars_join`, `pipeline_history`.

---

## Contract changes vs the v1 backend (`backend/app`)

| Change | v1 | v2 (flow) |
|---|---|---|
| `announce_date` (events) | hardcoded, partly wrong dates | always `null` |
| `qc_notes` | array of prose strings | array of `{ticker, code, detail}` |
| run counters | `rows_upserted` only | split: instruments/bars/events + `source` |
| drift `day_offset` | calendar days | trading days (bar index deltas) |
| unknown earnings | silently filtered out of candidates | kept, flagged `earnings_unknown` |
| event effective dates | from hardcoded dict (DELL/ERIE wrong) | from Wikipedia truth; stale rows self-correct |
| health while DB down | reported `ok` | `status: "degraded"`, `db: "error"` |
| DELL/ERIE effective date | 2024-12-23 (wrong) | 2024-09-23 (corrected) |
