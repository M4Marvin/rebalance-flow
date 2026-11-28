"""Request models. Response shapes are documented by the routes themselves."""
from __future__ import annotations

from pydantic import BaseModel, Field


class FlowInput(BaseModel):
    price_usd: float = Field(gt=0)
    total_market_cap_bn: float = Field(gt=0)
    free_float_pct: float = Field(gt=0, le=100)
    tracking_aum_bn: float = Field(default=7000.0, gt=0)
    index_total_float_mcap_bn: float = Field(default=48000.0, gt=0)
    adv_30d_shares: int = Field(gt=0)
    override_weight_pct: float | None = Field(default=None, gt=0, le=100)
