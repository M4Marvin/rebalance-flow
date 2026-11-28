export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api${path}`, init);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

export type Estimate = {
  float_mcap_bn: number; implied_weight_pct: number;
  passive_dollar_demand_usd: number; passive_shares_to_buy: number;
  days_of_adv: number; pct_of_free_float: number;
};
export type Sens = { free_float_pct: number; days_of_adv: number; passive_dollar_demand_usd: number };
export type Candidate = {
  ticker: string; assumed_free_float_pct: number; implied_weight_pct: number;
  passive_dollar_demand_usd: number; days_of_adv: number;
};
export type Event = {
  id: number; ticker: string; company_name: string; action: string;
  announce_date: string; effective_date: string;
  est_passive_days_adv: number | null; drift_series: { day_offset: number; cum_return_pct: number; vol_ratio: number }[];
};
export type Run = {
  run_id: string; started_at: string; finished_at: string; rows_upserted: number;
  qc_passed: number; qc_flagged: number; qc_notes: string[]; duration_ms: number; status: string;
};
export type Bench = {
  query: string; execution_time_ms: number; planning_time_ms: number;
  rows_returned: number; scan: string; index_used: string;
};

export const postEstimate = (body: object) =>
  api<{ estimate: Estimate; sensitivity: Sens[] }>("/flows/estimate", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
export const getCandidates = () => api<{ candidates: Candidate[] }>("/candidates");
export const getEvents = () => api<{ events: Event[] }>("/events/historical");
export const getRuns = () => api<{ runs: Run[] }>("/pipeline/status");
export const getBenchmarks = () => api<{ benchmarks: Bench[] }>("/benchmarks");
