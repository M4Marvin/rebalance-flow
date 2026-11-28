"""Pure math tests. No Postgres, no network, no fixtures — must run anywhere."""
from __future__ import annotations

import pytest

from app import math_engine


def test_estimate_flow_standard_case():
    # $100B cap, 20% float -> $20B float; index $48T float cap -> ~0.0417% weight;
    # 7000B AUM -> $2.92B demand; $250 price -> 11.7M shares; ADV 10M -> 1.17 days.
    est = math_engine.estimate_flow(250.0, 100.0, 20.0, 7000.0, 48000.0, 10_000_000)
    assert est["float_mcap_bn"] == pytest.approx(20.0)
    assert est["implied_weight_pct"] == pytest.approx(20.0 / 48020.0 * 100.0, rel=1e-6)
    assert est["passive_dollar_demand_usd"] == pytest.approx(7000e9 * est["implied_weight_pct"] / 100)
    assert est["days_of_adv"] == pytest.approx(est["passive_shares_to_buy"] / 10_000_000)
    assert est["pct_of_free_float"] == pytest.approx(100 * est["passive_shares_to_buy"] / est["free_float_shares"])


def test_estimate_flow_rejects_bad_input():
    with pytest.raises(ValueError):
        math_engine.estimate_flow(0, 100, 20, 7000, 48000, 100)
    with pytest.raises(ValueError):
        math_engine.estimate_flow(10, 100, 0, 7000, 48000, 100)  # float 0
    with pytest.raises(ValueError):
        math_engine.estimate_flow(10, 100, 20, -1, 48000, 100)


def test_estimate_flow_override_weight():
    est = math_engine.estimate_flow(100.0, 100.0, 50.0, 7000.0, 48000.0, 1_000_000,
                                    override_weight_pct=1.0)
    assert est["implied_weight_pct"] == 1.0
    assert est["passive_dollar_demand_usd"] == pytest.approx(70e9)


def test_tighter_float_signature():
    """For fixed cap/ADV, a HIGHER float -> larger index weight -> MORE days of ADV.
    (And demand/free-float ~ tracking AUM / index cap, so it barely moves.)"""
    sens = math_engine.float_sensitivity(
        {"price_usd": 100.0, "total_market_cap_bn": 100.0, "tracking_aum_bn": 7000.0,
         "index_total_float_mcap_bn": 48000.0, "adv_30d_shares": 5_000_000,
         "override_weight_pct": None},
        [10.0, 50.0, 100.0],
    )
    assert sens[0]["days_of_adv"] < sens[1]["days_of_adv"] < sens[2]["days_of_adv"]
    # demand as % of free float ~ AUM / index cap, ~constant across floats
    est10 = math_engine.estimate_flow(100.0, 100.0, 10.0, 7000.0, 48000.0, 5_000_000)
    est100 = math_engine.estimate_flow(100.0, 100.0, 100.0, 7000.0, 48000.0, 5_000_000)
    assert est10["pct_of_free_float"] == pytest.approx(est100["pct_of_free_float"], rel=0.01)


def test_screen_candidates_filters_and_ranks():
    rows = [
        {"ticker": "SMALL", "total_market_cap_bn": 5.0, "adv_30d_dollar": 1e9,
         "price_usd": 10.0, "adv_30d_shares": 1e8, "ttm_net_income_positive": True, "in_sp500": False},
        {"ticker": "BIGOK", "total_market_cap_bn": 80.0, "adv_30d_dollar": 5e8,
         "price_usd": 200.0, "adv_30d_shares": 2_500_000, "ttm_net_income_positive": True,
         "free_float_pct": 30.0, "in_sp500": False},
        {"ticker": "MEMBER", "total_market_cap_bn": 900.0, "adv_30d_dollar": 9e9,
         "price_usd": 300.0, "adv_30d_shares": 3e7, "ttm_net_income_positive": True,
         "free_float_pct": 80.0, "in_sp500": True},
        {"ticker": "NOEARN", "total_market_cap_bn": 90.0, "adv_30d_dollar": 9e9,
         "price_usd": 100.0, "adv_30d_shares": 9e7, "ttm_net_income_positive": False,
         "in_sp500": False},
    ]
    out = math_engine.screen_candidates(rows)
    assert [c["ticker"] for c in out] == ["BIGOK"]  # SMALL < cap floor, MEMBER in index, NOEARN unprofitable


def test_screen_candidates_skips_missing_data():
    rows = [{"ticker": "NODATA", "total_market_cap_bn": None, "adv_30d_dollar": 1e9,
             "price_usd": None, "adv_30d_shares": None,
             "ttm_net_income_positive": True, "in_sp500": False}]
    assert math_engine.screen_candidates(rows) == []
