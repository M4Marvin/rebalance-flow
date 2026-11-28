"""Pure derivation tests: seed record -> instrument, QC, drift series.

No Postgres. app.ingest imports app.db but the pool is lazy, so nothing connects.
"""
from __future__ import annotations

import datetime as dt

import pytest

from app.ingest import derive_instrument, drift_series, qc_checks


def _bars(*closes: float) -> list[dict]:
    """Synthetic ascending trading days with unit volume."""
    return [{"trade_date": f"2024-01-{d:02d}", "close_usd": c, "volume": 1000}
            for d, c in enumerate(closes, start=2)]


def test_derive_instrument_full_record():
    bars = _bars(10.0, 11.0, 12.0, 12.0, 12.0)
    rec = {"ticker": "XYZ", "name": "Xyz Corp", "in_sp500": True, "cik": "123",
           "shares_outstanding": 1_000_000, "shares_as_of": "2024-01-05",
           "free_float_pct": None, "bars": bars}
    inst = derive_instrument(rec)
    assert inst["ticker"] == "XYZ"
    assert inst["price_usd"] == 12.0  # latest close
    assert inst["adv_30d_shares"] == 1000
    assert inst["total_market_cap_bn"] == pytest.approx(12.0 * 1_000_000 / 1e9)
    assert inst["free_float_pct"] is None  # never invented


def test_derive_instrument_empty_bars():
    inst = derive_instrument({"ticker": "XYZ", "bars": []})
    assert inst["price_usd"] is None
    assert inst["adv_30d_shares"] is None
    assert inst["total_market_cap_bn"] is None


def test_derive_adv_uses_mean_of_window():
    bars = _bars(10.0, 10.0) + [
        {"trade_date": f"2024-01-{d:02d}", "close_usd": 10.0, "volume": v}
        for d, v in enumerate(range(100, 130), start=4)
    ]
    inst = derive_instrument({"ticker": "XYZ", "bars": bars})
    expected = round(sum(b["volume"] for b in bars[-30:]) / len(bars[-30:]))
    assert inst["adv_30d_shares"] == expected


def test_qc_flags_and_passes():
    bars = _bars(10.0, 12.0) + [{"trade_date": "2024-01-04", "close_usd": 20.0, "volume": 1000}]
    inst = derive_instrument({"ticker": "XYZ", "shares_outstanding": 500, "bars": bars})
    passed, flagged = qc_checks(inst, bars)
    assert any("SEC shares outstanding present" in p for p in passed)
    assert any("no usable close price" not in p for p in passed)
    assert any("free float unknown" in f for f in flagged)  # float is None
    assert any("close jump >45%" in f for f in flagged)     # 10 -> 12 -> 20 has a 66% jump


def test_qc_missing_shares_and_price():
    inst = derive_instrument({"ticker": "XYZ", "bars": []})
    passed, flagged = qc_checks(inst, [])
    assert any("no usable close price" in f for f in flagged)
    assert any("SEC shares outstanding missing" in f for f in flagged)


def test_qc_negative_volume():
    bars = _bars(10.0) + [{"trade_date": "2024-01-04", "close_usd": 10.0, "volume": -5}]
    inst = derive_instrument({"ticker": "XYZ", "shares_outstanding": 500, "bars": bars})
    _, flagged = qc_checks(inst, bars)
    assert any("negative volume" in f for f in flagged)


def test_drift_series_offsets_and_base():
    # 40 continuous calendar dates so there is no gap between bars.
    # NOTE: drift_series offsets are CALENDAR days (issue to fix: trading days);
    # with contiguous dates both definitions coincide, so this stays valid then too.
    start = dt.date(2024, 1, 1)
    bars = [{"trade_date": (start + dt.timedelta(days=i)).isoformat(),
             "close_usd": 10.0 + i, "volume": 100}
            for i in range(46)]
    eff = "2024-02-05"  # index 35 in the list
    series = drift_series(bars, eff, window=10)
    assert series, "expected a series when enough bars surround the date"
    assert series[0]["day_offset"] == -10
    assert series[-1]["day_offset"] >= 0
    assert series[-1]["day_offset"] == 10
    base_idx = next(i for i, b in enumerate(bars) if b["trade_date"] == eff) - 10
    base = bars[base_idx]["close_usd"]
    at_zero = next(p for p in series if p["day_offset"] == 0)
    # cum_return at day 0 = 10 bars of growth after the base
    assert at_zero["cum_return_pct"] == pytest.approx(100.0 * (bars[base_idx + 10]["close_usd"] / base - 1))
    assert all(p["vol_ratio"] == 1.0 for p in series)  # every bar has the same volume


def test_drift_series_empty_when_insufficient_history():
    bars = _bars(10.0, 11.0, 12.0)
    assert drift_series(bars, "2024-01-03", window=10) == []
    assert drift_series(bars, "2024-03-01") == []  # date not in bars
