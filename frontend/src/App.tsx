import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from "recharts";
import { getCandidates, getEvents, postEstimate, type Estimate } from "./api";

const fmtUsd = (n: number) =>
  n >= 1e9 ? `$${(n / 1e9).toFixed(2)}B` : n >= 1e6 ? `$${(n / 1e6).toFixed(1)}M` : `$${n.toFixed(0)}`;

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-neutral-200 p-3">
      <div className="text-xs text-neutral-500">{label}</div>
      <div className="mt-1 text-lg font-semibold">{value}</div>
    </div>
  );
}

function Simulator() {
  const [form, setForm] = useState({
    price_usd: 250, total_market_cap_bn: 100, free_float_pct: 12,
    tracking_aum_bn: 7000, index_total_float_mcap_bn: 48000, adv_30d_shares: 5_000_000,
  });
  const mut = useMutation({ mutationFn: postEstimate });

  const presets: [string, typeof form][] = [
    ["Tight-Float Large IPO ($150B cap, 12% float)", { price_usd: 500, total_market_cap_bn: 150, free_float_pct: 12, tracking_aum_bn: 7000, index_total_float_mcap_bn: 48000, adv_30d_shares: 3_000_000 }],
    ["Standard Large IPO ($60B cap, 25% float)", { price_usd: 200, total_market_cap_bn: 60, free_float_pct: 25, tracking_aum_bn: 7000, index_total_float_mcap_bn: 48000, adv_30d_shares: 4_000_000 }],
  ];

  const { data: cands } = useQuery({ queryKey: ["candidates"], queryFn: getCandidates });
  const est: Estimate | undefined = mut.data?.estimate;
  const sens = mut.data?.sensitivity ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {presets.map(([name, p]) => (
          <button key={name} onClick={() => setForm(p)}
            className="rounded border border-neutral-300 px-3 py-1.5 text-sm hover:bg-neutral-100">
            {name}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
        {([
          ["price_usd", "Share Price ($)"], ["total_market_cap_bn", "Market Cap ($B)"],
          ["free_float_pct", "Free Float (%)"], ["tracking_aum_bn", "Tracking AUM ($B)"],
          ["index_total_float_mcap_bn", "Index Float Cap ($B)"], ["adv_30d_shares", "30d ADV (shares)"],
        ] as const).map(([k, label]) => (
          <label key={k} className="text-sm">
            <span className="text-neutral-600">{label}</span>
            <input type="number" className="mt-1 w-full rounded border border-neutral-300 px-2 py-1.5"
              value={form[k]} onChange={(e) => setForm({ ...form, [k]: Number(e.target.value) })} />
          </label>
        ))}
      </div>
      <button onClick={() => mut.mutate(form)}
        className="rounded bg-neutral-900 px-4 py-2 text-sm text-white hover:bg-neutral-700">
        Estimate flow
      </button>
      {est && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <Metric label="Implied index weight" value={`${est.implied_weight_pct.toFixed(3)}%`} />
            <Metric label="Passive dollar flow" value={fmtUsd(est.passive_dollar_demand_usd)} />
            <Metric label="Shares to buy" value={est.passive_shares_to_buy.toLocaleString(undefined, { maximumFractionDigits: 0 })} />
            <Metric label="Days of ADV" value={est.days_of_adv.toFixed(2)} />
            <Metric label="% of free float" value={`${est.pct_of_free_float.toFixed(1)}%`} />
          </div>
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={sens}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="free_float_pct" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v: number) => v.toFixed(2)} />
                <Bar dataKey="days_of_adv" fill="#555" />
              </BarChart>
            </ResponsiveContainer>
            <p className="mt-1 text-center text-xs text-neutral-500">Days of ADV vs free float % (higher float = larger index weight = more forced buying, at fixed ADV)</p>
          </div>
        </>
      )}
      {cands && cands.candidates.length > 0 && (
        <div>
          <h3 className="mt-2 text-sm font-semibold">Public S&P 500 eligibility screen (float assumed 50% where unknown)</h3>
          <table className="mt-2 w-full text-sm">
            <thead><tr className="border-b text-left text-neutral-500">
              <th className="py-1">Ticker</th><th>Weight est</th><th>Flow est</th><th>Days of ADV</th><th></th>
            </tr></thead>
            <tbody>
              {cands.candidates.slice(0, 10).map((c) => (
                <tr key={c.ticker} className="border-b border-neutral-100">
                  <td className="py-1 font-medium">{c.ticker}</td>
                  <td>{c.implied_weight_pct.toFixed(3)}%</td>
                  <td>{fmtUsd(c.passive_dollar_demand_usd)}</td>
                  <td>{c.days_of_adv.toFixed(2)}</td>
                  <td>
                    <button className="text-xs underline"
                      onClick={() => mut.mutate({
                        price_usd: form.price_usd, total_market_cap_bn: form.total_market_cap_bn,
                        free_float_pct: c.assumed_free_float_pct, tracking_aum_bn: form.tracking_aum_bn,
                        index_total_float_mcap_bn: form.index_total_float_mcap_bn, adv_30d_shares: form.adv_30d_shares,
                      })}>simulate</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Historical() {
  const { data, isLoading } = useQuery({ queryKey: ["events"], queryFn: getEvents });
  const [sel, setSel] = useState(0);
  if (isLoading) return <p className="text-sm text-neutral-500">Loading...</p>;
  const events = data?.events ?? [];
  if (!events.length) return <p className="text-sm text-neutral-500">No events ingested yet.</p>;
  const ev = events[Math.min(sel, events.length - 1)];
  return (
    <div className="space-y-3">
      <select className="rounded border border-neutral-300 px-2 py-1.5 text-sm"
        value={sel} onChange={(e) => setSel(Number(e.target.value))}>
        {events.map((e, i) => (
          <option key={e.id} value={i}>{e.ticker} - effective {e.effective_date}</option>
        ))}
      </select>
      <div className="h-64">
        <ResponsiveContainer>
          <LineChart data={ev.drift_series}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="day_offset" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Line type="monotone" dataKey="cum_return_pct" stroke="#555" dot={false} />
          </LineChart>
        </ResponsiveContainer>
        <p className="mt-1 text-center text-xs text-neutral-500">Cumulative return %, T-10 to T+10 around the effective date</p>
      </div>
      <div className="h-56">
        <ResponsiveContainer>
          <BarChart data={ev.drift_series}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="day_offset" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Bar dataKey="vol_ratio" fill="#888" />
          </BarChart>
        </ResponsiveContainer>
        <p className="mt-1 text-center text-xs text-neutral-500">Volume as a multiple of the pre-event 25-day average</p>
      </div>
    </div>
  );
}

function Pipeline() {
  const qcq = useQueryClient();
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => import("./api").then((m) => m.getRuns()) });
  const bench = useMutation({
    mutationFn: () => import("./api").then((m) => m.getBenchmarks()),
    onSuccess: () => qcq.invalidateQueries({ queryKey: ["runs"] }),
  });
  return (
    <div className="space-y-4">
      <div>
        <button onClick={() => bench.mutate()} disabled={bench.isPending}
          className="rounded bg-neutral-900 px-4 py-2 text-sm text-white hover:bg-neutral-700">
          {bench.isPending ? "Running..." : "Run Postgres benchmarks"}
        </button>
        {bench.data && (
          <table className="mt-3 w-full text-sm">
            <thead><tr className="border-b text-left text-neutral-500">
              <th className="py-1">Query</th><th>Exec (ms)</th><th>Plan (ms)</th><th>Rows</th><th>Index</th>
            </tr></thead>
            <tbody>
              {bench.data.benchmarks.map((b) => (
                <tr key={b.query} className="border-b border-neutral-100">
                  <td className="py-1 font-medium">{b.query}</td>
                  <td>{b.execution_time_ms}</td><td>{b.planning_time_ms}</td>
                  <td>{b.rows_returned}</td><td>{b.index_used}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {runs.data && (
        <div>
          <h3 className="text-sm font-semibold">Pipeline runs</h3>
          <table className="mt-2 w-full text-sm">
            <thead><tr className="border-b text-left text-neutral-500">
              <th className="py-1">Run</th><th>Rows</th><th>QC ok</th><th>QC flagged</th><th>ms</th><th>Status</th>
            </tr></thead>
            <tbody>
              {runs.data.runs.slice(0, 8).map((r) => (
                <tr key={r.run_id} className="border-b border-neutral-100">
                  <td className="py-1 font-mono text-xs">{r.run_id.slice(0, 8)}</td>
                  <td>{r.rows_upserted}</td><td>{r.qc_passed}</td><td>{r.qc_flagged}</td>
                  <td>{r.duration_ms.toFixed(0)}</td><td>{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<"flow" | "history" | "pipeline">("flow");
  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <header className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold">rebalance-flow</h1>
          <p className="text-xs text-neutral-500">
            Open-data prototype using public market data only (Nasdaq historical + SEC EDGAR shares + Wikipedia S&P membership). Not financial advice.
          </p>
        </div>
        <nav className="flex gap-2 text-sm">
          <a className="underline" href="/docs">API docs</a>
          <a className="underline" href="https://github.com/M4Marvin/rebalance-flow">repo</a>
          <a className="underline" href="https://github.com/M4Marvin/swapdock">deployed with swapdock</a>
        </nav>
      </header>
      <div className="mb-4 flex gap-1 border-b">
        {([["flow", "Flow Simulator"], ["history", "Historical Drift"], ["pipeline", "Pipeline & Benchmarks"]] as const).map(([k, label]) => (
          <button key={k} onClick={() => setTab(k)}
            className={`px-3 py-2 text-sm ${tab === k ? "border-b-2 border-neutral-900 font-semibold" : "text-neutral-500"}`}>
            {label}
          </button>
        ))}
      </div>
      {tab === "flow" && <Simulator />}
      {tab === "history" && <Historical />}
      {tab === "pipeline" && <Pipeline />}
    </div>
  );
}
