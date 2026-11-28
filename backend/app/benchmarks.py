"""Real Postgres benchmarks: EXPLAIN (ANALYZE, FORMAT JSON) on three real queries."""
from __future__ import annotations

import json

from . import db

QUERIES = {
    "candidate_screen": """
        SELECT ticker, price_usd, total_market_cap_bn, adv_30d_shares
        FROM instruments
        WHERE in_sp500 = FALSE
          AND total_market_cap_bn >= 20.5
          AND COALESCE(adv_30d_shares, 0) * COALESCE(price_usd, 0) >= 50000000
        ORDER BY total_market_cap_bn DESC
    """,
    "latest_bars_join": """
        SELECT i.ticker, b.trade_date, b.close_usd, b.volume
        FROM instruments i
        JOIN daily_bars b ON b.ticker = i.ticker
        WHERE b.trade_date = (SELECT MAX(trade_date) FROM daily_bars)
        ORDER BY b.volume DESC
        LIMIT 20
    """,
    "pipeline_history": """
        SELECT run_id, started_at, rows_upserted, qc_flagged, status
        FROM pipeline_runs
        ORDER BY started_at DESC
        LIMIT 15
    """,
}


def run_benchmarks() -> list[dict]:
    out = []
    with db.conn() as c:
        for name, sql in QUERIES.items():
            cur = c.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
            raw = cur.fetchone()[0]
            plan = raw if isinstance(raw, list) else json.loads(raw)  # psycopg3 may auto-parse JSON
            plan = plan[0]
            p = plan["Plan"]
            out.append({
                "query": name,
                "execution_time_ms": round(plan.get("Execution Time", 0), 3),
                "planning_time_ms": round(plan.get("Planning Time", 0), 3),
                "rows_returned": p.get("Actual Rows", p.get("Rows", 0)),
                "scan": p.get("Node Type", ""),
                "index_used": _index_of(p),
            })
    return out


def _index_of(node) -> str:
    if node.get("Index Name"):
        return node["Index Name"]
    for child in node.get("Plans", []):
        found = _index_of(child)
        if found:
            return found
    return "seq scan"
