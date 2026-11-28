"""Pure derivation tests for flow.derive (no Postgres)."""
from __future__ import annotations

import pytest

from flow.derive import derive_instrument, drift_series, qc_checks


def _bars(*closes: float) -> list[dict]:
    return [{"trade_date": f"2024-01-{d:02d}", "close_usd": c, "volume": 1000}
            for d, c in enumerate(closes, start=2)]


def test_derive_instrument_full_record():
    rec = {"ticker": "XYZ", "name": "Xyz Corp", "in_sp500": True, "cik": "123",
           "shares_outstanding": 1_000_000, "shares_as_of": "2024-01-05",
           "free_float_pct": None, "bars": _bars(10.0, 11.0, 12.0, 12.0, 12.0)}
    inst = derive_instrument(rec)
    assert inst["price_usd"] == 12.0
    assert inst["adv_30d_shares"] == 1000
    assert inst["total_market_cap_bn"] == pytest.approx(12.0 * 1_000_000 / 1e9)
    assert inst["free_float_pct"] is None
    assert inst["ttm_net_income_positive"] is None  # never invented


def test_derive_instrument_empty_bars():
    inst = derive_instrument({"ticker": "XYZ", "bars": []})
    assert inst["price_usd"] is None and inst["total_market_cap_bn"] is None


def test_qc_structured_notes():
    bars = _bars(10.0, 12.0) + [{"trade_date": "2024-01-04", "close_usd": 20.0, "volume": -5}]
    inst = derive_instrument({"ticker": "XYZ", "shares_outstanding": 500, "bars": bars})
    passed, flagged = qc_checks(inst, bars)
    codes = {n.code for n in flagged}
    assert {"float_unknown", "earnings_unknown", "price_jump", "negative_volume"} <= codes
    assert all(n.ticker == "XYZ" for n in passed + flagged)
    assert all(n.detail for n in passed + flagged)
    assert {n.code for n in passed} >= {"price_ok", "shares_ok"}


def test_qc_missing_shares_and_price():
    inst = derive_instrument({"ticker": "XYZ", "bars": []})
    _, flagged = qc_checks(inst, [])
    codes = {n.code for n in flagged}
    assert "no_price" in codes and "no_shares" in codes


def test_drift_series_offsets_are_trading_days():
    """Offsets are bar-index deltas: a weekend gap must not distort the axis."""
    bars = _bars(10.0, 11.0, 12.0) + [
        {"trade_date": f"2024-02-{d:02d}", "close_usd": 10.0 + i, "volume": 1000}
        for i, d in enumerate(range(1, 13), start=3)  # gap Jan 4 -> Feb 1
    ]
    eff = "2024-02-03"  # 3rd Feb bar, well past the window edge
    series = drift_series(bars, eff, window=5)
    offs = [p["day_offset"] for p in series]
    assert offs == list(range(-5, 6))  # exactly window..+window, no calendar noise
    assert series[0]["vol_ratio"] == pytest.approx(1.0)
    assert [p["cum_return_pct"] for p in series][0] == 0.0


def test_drift_series_empty_when_insufficient_history():
    bars = _bars(10.0, 11.0, 12.0)
    assert drift_series(bars, "2024-01-03", window=10) == []
    assert drift_series(bars, "2024-03-01") == []
