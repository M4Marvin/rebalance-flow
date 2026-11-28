"""Pure derivation: seed record -> instrument row, QC notes, drift series.

No I/O. QC notes are structured {ticker, code, detail} objects, not prose strings.
drift_series offsets are TRADING-day offsets (bar index deltas), fixing the old
calendar-day behaviour that broke across weekends.
"""
from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class QcNote:
    ticker: str
    code: str      # stable machine-readable id, e.g. "no_price", "float_unknown"
    detail: str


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
        "ttm_net_income_positive": None,  # unknown from public sources: no invention
    }


def qc_checks(instrument: dict, bars: list[dict]) -> tuple[list[QcNote], list[QcNote]]:
    """Returns (passed, flagged). Explicit, small, honest."""
    passed, flagged = [], []
    t = instrument["ticker"]
    if instrument["price_usd"] and instrument["price_usd"] > 0:
        passed.append(QcNote(t, "price_ok", "close price present and positive"))
    else:
        flagged.append(QcNote(t, "no_price", "no usable close price in bars"))
    if instrument["shares_outstanding"]:
        passed.append(QcNote(t, "shares_ok", "SEC shares outstanding present"))
    else:
        flagged.append(QcNote(t, "no_shares", "SEC shares outstanding missing - market cap null"))
    if instrument["free_float_pct"] is None:
        flagged.append(QcNote(t, "float_unknown", "free float unknown from public sources (user input)"))
    if instrument["ttm_net_income_positive"] is None:
        flagged.append(QcNote(t, "earnings_unknown", "ttm net income unknown - screen keeps the stock"))
    big_jumps = [
        (bars[i - 1]["trade_date"], 100.0 * (bars[i]["close_usd"] / bars[i - 1]["close_usd"] - 1))
        for i in range(1, len(bars))
        if bars[i - 1]["close_usd"] and abs(bars[i]["close_usd"] / bars[i - 1]["close_usd"] - 1) > 0.45
    ]
    if big_jumps:
        flagged.append(QcNote(t, "price_jump", f"close jump >45% (possible unadjusted split): {big_jumps}"))
    if any(b["volume"] < 0 for b in bars):
        flagged.append(QcNote(t, "negative_volume", "negative volume in bars"))
    else:
        passed.append(QcNote(t, "volumes_ok", "volumes sane"))
    return passed, flagged


def drift_series(bars: list[dict], effective_date: str, window: int = 10) -> list[dict]:
    """Cumulative return + volume ratio around an inclusion effective date.

    day_offset counts TRADING days relative to the effective date (bar index
    difference), so weekends and holidays do not distort the axis.
    """
    idx = next((i for i, b in enumerate(bars) if b["trade_date"] == effective_date), None)
    if idx is None or idx < window:
        return []
    base = bars[idx - window]["close_usd"]
    pre_vol = [b["volume"] for b in bars[max(0, idx - window - 25): idx]]
    pre_avg = statistics.mean(pre_vol) if pre_vol else 0
    series = []
    for off, b in enumerate(bars[max(0, idx - window): min(len(bars), idx + window + 1)], start=-window):
        series.append({
            "day_offset": off,
            "cum_return_pct": 100.0 * (b["close_usd"] / base - 1),
            "vol_ratio": (b["volume"] / pre_avg) if pre_avg else 0.0,
        })
    return series


def note_dicts(notes: list[QcNote]) -> list[dict]:
    return [asdict(n) for n in notes]
