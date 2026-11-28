/**
 * Schemas mirroring docs/API.md — the one place the backend contract is typed.
 * Nulls are honest: `announce_date` and `est_passive_days_adv` really are null.
 */
import { Schema } from "effect"

export const QcNote = Schema.Struct({
  ticker: Schema.String,
  code: Schema.String,
  detail: Schema.String
})

export const Health = Schema.Struct({
  status: Schema.Literals(["ok", "degraded"]),
  db: Schema.Literals(["ok", "error"]),
  instruments: Schema.NullOr(Schema.Number),
  last_run_id: Schema.NullOr(Schema.String)
})

export const Estimate = Schema.Struct({
  float_mcap_bn: Schema.Number,
  free_float_shares: Schema.Number,
  implied_weight_pct: Schema.Number,
  passive_dollar_demand_usd: Schema.Number,
  passive_shares_to_buy: Schema.Number,
  days_of_adv: Schema.Number,
  pct_of_free_float: Schema.Number
})

export const SensitivityRow = Schema.Struct({
  free_float_pct: Schema.Number,
  days_of_adv: Schema.Number,
  passive_dollar_demand_usd: Schema.Number
})

export const EstimateResult = Schema.Struct({
  estimate: Estimate,
  sensitivity: Schema.Array(SensitivityRow)
})

export const EstimateInput = Schema.Struct({
  price_usd: Schema.Number,
  total_market_cap_bn: Schema.Number,
  free_float_pct: Schema.Number,
  tracking_aum_bn: Schema.Number,
  index_total_float_mcap_bn: Schema.Number,
  adv_30d_shares: Schema.Number,
  override_weight_pct: Schema.NullOr(Schema.Number)
})

export const Candidate = Schema.Struct({
  ticker: Schema.String,
  assumed_free_float_pct: Schema.Number,
  implied_weight_pct: Schema.Number,
  passive_dollar_demand_usd: Schema.Number,
  days_of_adv: Schema.Number
})

export const Candidates = Schema.Struct({
  candidates: Schema.Array(Candidate)
})

export const DriftPoint = Schema.Struct({
  day_offset: Schema.Number,
  cum_return_pct: Schema.Number,
  vol_ratio: Schema.Number
})

export const Event = Schema.Struct({
  id: Schema.Number,
  ticker: Schema.String,
  company_name: Schema.String,
  action: Schema.String,
  announce_date: Schema.NullOr(Schema.String),
  effective_date: Schema.String,
  est_passive_days_adv: Schema.NullOr(Schema.Number),
  drift_series: Schema.Array(DriftPoint)
})

export const Events = Schema.Struct({ events: Schema.Array(Event) })

export const Run = Schema.Struct({
  run_id: Schema.String,
  started_at: Schema.String,
  finished_at: Schema.String,
  source: Schema.String,
  instruments_upserted: Schema.Number,
  bars_upserted: Schema.Number,
  events_upserted: Schema.Number,
  rows_upserted: Schema.Number,
  qc_passed: Schema.Number,
  qc_flagged: Schema.Number,
  qc_notes: Schema.Array(QcNote),
  duration_ms: Schema.Number,
  status: Schema.String
})

export const Runs = Schema.Struct({ runs: Schema.Array(Run) })

/** docs/API.md ingest response (subset; extra keys are stripped on decode). */
export const IngestResult = Schema.Struct({
  run_id: Schema.String,
  instruments_upserted: Schema.Number,
  bars_upserted: Schema.Number,
  events_upserted: Schema.Number,
  qc_passed: Schema.Number,
  qc_flagged: Schema.Number,
  qc_notes: Schema.Array(QcNote),
  status: Schema.String
})

export const Bench = Schema.Struct({
  query: Schema.String,
  execution_time_ms: Schema.Number,
  planning_time_ms: Schema.Number,
  rows_returned: Schema.Number,
  scan: Schema.String,
  index_used: Schema.String
})

export const Benchmarks = Schema.Struct({ benchmarks: Schema.Array(Bench) })

export type QcNote = typeof QcNote.Type
export type Health = typeof Health.Type
export type Estimate = typeof Estimate.Type
export type SensitivityRow = typeof SensitivityRow.Type
export type EstimateResult = typeof EstimateResult.Type
export type EstimateInput = typeof EstimateInput.Type
export type Candidate = typeof Candidate.Type
export type Event = typeof Event.Type
export type DriftPoint = typeof DriftPoint.Type
export type Run = typeof Run.Type
export type IngestResult = typeof IngestResult.Type
export type Bench = typeof Bench.Type
