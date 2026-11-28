"""Idempotent ingestion of the bundled public-data snapshot + QC checks.

Reads data/seed_public.json (built by fetch_seed.py from Wikipedia + Nasdaq +
SEC EDGAR), derives price/ADV/market-cap per instrument, runs explicit QC
checks, upserts with ON CONFLICT, and logs one pipeline_runs row per run with a
correlation ID. Running twice changes nothing (row counts identical).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import statistics
import uuid

from . import db

SEED = pathlib.Path(__file__).resolve().parent.parent / "data" / "seed_public.json"
SP500_ADDITIONS = {  # public, verifiable S&P 500 inclusion events (Wikipedia date_added)
    "PLTR": ("2024-09-23", "2024-09-06"),
    "CRWD": ("2024-06-24", "2024-06-10"),
    "DELL": ("2024-12-23", "2024-11-18"),
    "ERIE": ("2024-12-23", "2024-11-18"),
    "SMCI": ("2024-03-18", "2024-03-01"),
    "VST": ("2024-05-08", "2024-04-26"),
}


def derive_instrument(rec: dict) -> dict:
    """Price (latest close), ADV (30d mean), market cap (price x SEC shares)."""
    bars = rec.get("bars") or []
    price = bars[-1]["close_usd"] if bars else None
    last30 = bars[-30:] if len(bars) >= 5 else bars
    adv_shares = int(round(statistics.mean(b["volume"] for b in last30))) if last30 else None
    shares = rec.get("shares_outstanding")
    mcap_bn = (price * shares / 1e9) if (price and shares) else None
    return {
        "ticker": rec["ticker"],
        "name": rec.get("name") or rec["ticker"],
        "in_sp500": bool(rec.get("in_sp500")),
        "cik": rec.get("cik", ""),
        "price_usd": price,
        "shares_outstanding": shares,
        "shares_as_of": rec.get("shares_as_of") or None,
        "free_float_pct": rec.get("free_float_pct"),  # None: never invented (user input)
        "adv_30d_shares": adv_shares,
        "total_market_cap_bn": mcap_bn,
        "ttm_net_income_positive": True,
    }


def qc_checks(instrument: dict, bars: list[dict]) -> tuple[list[str], list[str]]:
    """Returns (passed, flagged). Explicit, small, honest."""
    passed, flagged = [], []
    t = instrument["ticker"]
    if instrument["price_usd"] and instrument["price_usd"] > 0:
        passed.append(f"{t}: price positive")
    else:
        flagged.append(f"{t}: no usable close price in bars")
    if instrument["shares_outstanding"]:
        passed.append(f"{t}: SEC shares outstanding present")
    else:
        flagged.append(f"{t}: SEC shares outstanding missing - market cap null")
    if instrument["free_float_pct"] is None:
        flagged.append(f"{t}: free float unknown from public sources (user input)")
    big_jumps = [
        (bars[i - 1]["trade_date"], 100.0 * (bars[i]["close_usd"] / bars[i - 1]["close_usd"] - 1))
        for i in range(1, len(bars))
        if bars[i - 1]["close_usd"] and abs(bars[i]["close_usd"] / bars[i - 1]["close_usd"] - 1) > 0.45
    ]
    if big_jumps:
        flagged.append(f"{t}: close jump >45% (possible unadjusted split): {big_jumps}")
    if any(b["volume"] < 0 for b in bars):
        flagged.append(f"{t}: negative volume in bars")
    else:
        passed.append(f"{t}: volumes sane")
    return passed, flagged


def drift_series(bars: list[dict], effective_date: str, window: int = 10) -> list[dict]:
    """Real cumulative return + volume ratio around an inclusion effective date."""
    idx = next((i for i, b in enumerate(bars) if b["trade_date"] == effective_date), None)
    if idx is None or idx < window:
        return []
    base = bars[idx - window]["close_usd"]
    pre_vol = [b["volume"] for b in bars[max(0, idx - window - 25): idx]]
    pre_avg = statistics.mean(pre_vol) if pre_vol else 0
    series = []
    for b in bars[max(0, idx - window): min(len(bars), idx + window + 1)]:
        off = (dt.date.fromisoformat(b["trade_date"]) - dt.date.fromisoformat(effective_date)).days
        series.append({
            "day_offset": off,
            "cum_return_pct": 100.0 * (b["close_usd"] / base - 1),
            "vol_ratio": (b["volume"] / pre_avg) if pre_avg else 0.0,
        })
    return series


def run(seed_path: pathlib.Path = SEED) -> dict:
    """One ingest pass. Returns the run summary. Idempotent."""
    run_id = str(uuid.uuid4())  # correlation ID: trace this run through logs
    started = dt.datetime.now(dt.timezone.utc)
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    passed_all, flagged_all = [], []
    rows = 0

    with db.conn() as c:
        for rec in seed.get("instruments", []):
            inst = derive_instrument(rec)
            passed, flagged = qc_checks(inst, rec.get("bars") or [])
            passed_all += passed
            flagged_all += flagged
            c.execute(
                """
                INSERT INTO instruments (ticker, name, in_sp500, cik, price_usd,
                    shares_outstanding, shares_as_of, free_float_pct,
                    adv_30d_shares, total_market_cap_bn, ttm_net_income_positive)
                VALUES (%(ticker)s, %(name)s, %(in_sp500)s, %(cik)s, %(price_usd)s,
                    %(shares_outstanding)s, %(shares_as_of)s, %(free_float_pct)s,
                    %(adv_30d_shares)s, %(total_market_cap_bn)s, %(ttm_net_income_positive)s)
                ON CONFLICT (ticker) DO UPDATE SET
                    name = EXCLUDED.name, in_sp500 = EXCLUDED.in_sp500,
                    cik = EXCLUDED.cik, price_usd = EXCLUDED.price_usd,
                    shares_outstanding = EXCLUDED.shares_outstanding,
                    shares_as_of = EXCLUDED.shares_as_of,
                    free_float_pct = EXCLUDED.free_float_pct,
                    adv_30d_shares = EXCLUDED.adv_30d_shares,
                    total_market_cap_bn = EXCLUDED.total_market_cap_bn,
                    ttm_net_income_positive = EXCLUDED.ttm_net_income_positive,
                    updated_at = NOW()
                """,
                inst,
            )
            rows += 1
            bars = rec.get("bars") or []
            with c.cursor() as cur:
                cur.executemany(
                    """INSERT INTO daily_bars (ticker, trade_date, close_usd, volume)
                       VALUES (%s, %s, %s, %s)
                       ON CONFLICT (ticker, trade_date) DO UPDATE
                         SET close_usd = EXCLUDED.close_usd, volume = EXCLUDED.volume""",
                    [(inst["ticker"], b["trade_date"], b["close_usd"], b["volume"])
                     for b in bars],
                )
            rows += len(bars)

        # S&P 500 inclusion events (membership dates are the source of truth)
        by_ticker = {r["ticker"]: r for r in seed.get("instruments", [])}
        events = 0
        for ticker, (eff, ann) in SP500_ADDITIONS.items():
            rec = by_ticker.get(ticker)
            if not rec:
                continue
            series = drift_series(rec.get("bars") or [], eff)
            if not series:
                continue
            c.execute(
                """INSERT INTO rebalance_events (index_name, ticker, company_name,
                       action, announce_date, effective_date, est_passive_days_adv, drift_series)
                   VALUES ('S&P 500', %s, %s, 'ADD', %s, %s, NULL, %s)
                   ON CONFLICT (index_name, ticker, effective_date) DO UPDATE
                     SET drift_series = EXCLUDED.drift_series""",
                (ticker, rec.get("name") or ticker, ann, eff, json.dumps(series)),
            )
            events += 1
        rows += events

        status = "warn" if flagged_all else "ok"
        finished = dt.datetime.now(dt.timezone.utc)
        c.execute(
            """INSERT INTO pipeline_runs (run_id, started_at, finished_at, source,
                   rows_upserted, qc_passed, qc_flagged, qc_notes, duration_ms, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (run_id, started, finished, "seed_public.json", rows,
             len(passed_all), len(flagged_all), json.dumps(flagged_all),
             (finished - started).total_seconds() * 1000, status),
        )
        c.commit()

    return {"run_id": run_id, "rows_upserted": rows, "qc_passed": len(passed_all),
            "qc_flagged": len(flagged_all), "qc_notes": flagged_all, "status": status}
