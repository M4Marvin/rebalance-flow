"""Pure flow math - deterministic, unit-tested, no I/O. Copied from app.math_engine
(verified identical by tests/test_flow_parity.py); the copy dies with the old app."""
from __future__ import annotations


def estimate_flow(
    price_usd: float,
    total_market_cap_bn: float,
    free_float_pct: float,
    tracking_aum_bn: float,
    index_total_float_mcap_bn: float,
    adv_30d_shares: int,
    override_weight_pct: float | None = None,
) -> dict:
    """Estimate the passive demand a full index inclusion creates for one stock.

    All inputs are real or user-supplied; nothing here invents data. The model is
    the standard desk approximation: index weight ~ free-float share of the
    index's float-adjusted capitalisation; passive demand = weight x tracking AUM.
    """
    if price_usd <= 0 or total_market_cap_bn <= 0 or adv_30d_shares <= 0:
        raise ValueError("price, market cap and ADV must be positive")
    if not (0 < free_float_pct <= 100):
        raise ValueError("free_float_pct must be in (0, 100]")
    if tracking_aum_bn <= 0 or index_total_float_mcap_bn <= 0:
        raise ValueError("AUM and index float cap must be positive")

    float_mcap_bn = total_market_cap_bn * (free_float_pct / 100.0)
    free_float_shares = (float_mcap_bn * 1e9) / price_usd
    if override_weight_pct is not None:
        if not (0 < override_weight_pct <= 100):
            raise ValueError("override_weight_pct must be in (0, 100]")
        implied_weight_pct = override_weight_pct
    else:
        implied_weight_pct = (float_mcap_bn / (index_total_float_mcap_bn + float_mcap_bn)) * 100.0
    passive_dollar_demand_usd = (tracking_aum_bn * 1e9) * (implied_weight_pct / 100.0)
    passive_shares_to_buy = passive_dollar_demand_usd / price_usd
    days_of_adv = passive_shares_to_buy / adv_30d_shares
    pct_of_free_float = (passive_shares_to_buy / free_float_shares) * 100.0

    return {
        "float_mcap_bn": float_mcap_bn,
        "free_float_shares": free_float_shares,
        "implied_weight_pct": implied_weight_pct,
        "passive_dollar_demand_usd": passive_dollar_demand_usd,
        "passive_shares_to_buy": passive_shares_to_buy,
        "days_of_adv": days_of_adv,
        "pct_of_free_float": pct_of_free_float,
    }


def float_sensitivity(base: dict, steps: list[float] | None = None) -> list[dict]:
    """How the forced-buying impact scales as the free float tightens."""
    steps = steps or [10.0, 15.0, 20.0, 30.0, 50.0, 75.0, 100.0]
    out = []
    for f in steps:
        r = estimate_flow(
            base["price_usd"],
            base["total_market_cap_bn"],
            f,
            base["tracking_aum_bn"],
            base["index_total_float_mcap_bn"],
            base["adv_30d_shares"],
            base.get("override_weight_pct"),
        )
        out.append({"free_float_pct": f, "days_of_adv": r["days_of_adv"],
                    "passive_dollar_demand_usd": r["passive_dollar_demand_usd"]})
    return out


# Current S&P 500 public eligibility guidelines (S&P's own methodology pages):
# unadjusted market cap >= 20.5B (2026 guideline band), positive earnings,
# liquidity / tradability and float floors.
SP500_MIN_MARKET_CAP_BN = 20.5
SP500_MIN_FLOAT_PCT = 10.0
SP500_MIN_DOLLAR_ADV = 50_000_000


def screen_candidates(
    rows: list[dict],
    *,
    tracking_aum_bn: float = 7000.0,
    index_total_float_mcap_bn: float = 48000.0,
    assumed_free_float_pct: float = 50.0,
) -> list[dict]:
    """Filter non-constituents to the public eligibility band and rank by impact.

    `rows` items need: ticker, total_market_cap_bn, adv_30d_dollar, price_usd,
    adv_30d_shares, ttm_net_income_positive, free_float_pct (may be None).
    Defaults are explicit keyword arguments fed from config, not buried literals.
    """
    out = []
    for r in rows:
        if r.get("in_sp500"):
            continue
        if r.get("total_market_cap_bn") is None or r.get("price_usd") is None or r.get("adv_30d_shares") is None:
            continue  # missing real data (e.g. SEC shares unavailable) -> not screenable
        if r["total_market_cap_bn"] < SP500_MIN_MARKET_CAP_BN:
            continue
        if r["adv_30d_dollar"] < SP500_MIN_DOLLAR_ADV:
            continue
        if r.get("ttm_net_income_positive") is False:
            continue  # only reject on a real negative; None/unknown stays in
        f = r.get("free_float_pct") or assumed_free_float_pct  # stated assumption when unknown
        est = estimate_flow(
            r["price_usd"], r["total_market_cap_bn"], f,
            tracking_aum_bn, index_total_float_mcap_bn,
            r["adv_30d_shares"],
        )
        out.append({
            "ticker": r["ticker"],
            "assumed_free_float_pct": f,
            "implied_weight_pct": est["implied_weight_pct"],
            "passive_dollar_demand_usd": est["passive_dollar_demand_usd"],
            "days_of_adv": est["days_of_adv"],
        })
    out.sort(key=lambda x: -x["days_of_adv"])
    return out
