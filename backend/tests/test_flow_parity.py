"""Prove flow.math is behaviour-identical to the old app.math_engine (pure, no DB)."""
from __future__ import annotations

import pytest

from app import math_engine
from flow import math as flow_math

SAMPLES = [
    (250.0, 100.0, 20.0, 7000.0, 48000.0, 10_000_000, None),
    (100.0, 500.0, 65.0, 7000.0, 48000.0, 2_500_000, None),
    (50.0, 22.5, 10.0, 7000.0, 48000.0, 500_000, None),
    (300.0, 900.0, 80.0, 7000.0, 48000.0, 30_000_000, 0.5),
]


@pytest.mark.parametrize("args", SAMPLES)
def test_estimate_flow_parity(args):
    assert math_engine.estimate_flow(*args) == flow_math.estimate_flow(*args)


@pytest.mark.parametrize("args", SAMPLES)
def test_sensitivity_parity(args):
    base = dict(zip(("price_usd", "total_market_cap_bn", "free_float_pct",
                     "tracking_aum_bn", "index_total_float_mcap_bn", "adv_30d_shares",
                     "override_weight_pct"), args))
    assert math_engine.float_sensitivity(base) == flow_math.float_sensitivity(base)


def test_screen_candidates_parity():
    rows = [
        {"ticker": "BIGOK", "total_market_cap_bn": 80.0, "adv_30d_dollar": 5e8,
         "price_usd": 200.0, "adv_30d_shares": 2_500_000, "ttm_net_income_positive": True,
         "free_float_pct": 30.0, "in_sp500": False},
        {"ticker": "MEMBER", "total_market_cap_bn": 900.0, "adv_30d_dollar": 9e9,
         "price_usd": 300.0, "adv_30d_shares": 3e7, "ttm_net_income_positive": True,
         "free_float_pct": 80.0, "in_sp500": True},
    ]
    # identical when earnings are KNOWN (True/False); same defaults the old engine buried
    old = math_engine.screen_candidates(rows)
    new = flow_math.screen_candidates(
        rows, tracking_aum_bn=7000.0, index_total_float_mcap_bn=48000.0,
        assumed_free_float_pct=50.0)
    assert old == new


def test_screen_candidates_unknown_earnings_is_a_designed_difference():
    """Old engine: `not r.get(ttm, True)` drops rows with UNKNOWN earnings (None).
    New engine: only a real False rejects; None stays in, and derive QC surfaces
    the assumption as an `earnings_unknown` note."""
    row = {"ticker": "NOFLOAT", "total_market_cap_bn": 40.0, "adv_30d_dollar": 2e8,
           "price_usd": 40.0, "adv_30d_shares": 5_000_000, "ttm_net_income_positive": None,
           "free_float_pct": None, "in_sp500": False}
    assert math_engine.screen_candidates([row]) == []  # old: filters unknown out
    new = flow_math.screen_candidates(
        [row], tracking_aum_bn=7000.0, index_total_float_mcap_bn=48000.0,
        assumed_free_float_pct=50.0)
    assert [c["ticker"] for c in new] == ["NOFLOAT"]   # new: keeps unknown in
