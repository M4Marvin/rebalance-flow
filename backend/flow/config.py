"""Runtime settings, read once. The only module allowed to touch os.environ."""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass

_DEFAULT_DSN = "postgresql://rebalance:rebalance@127.0.0.1:5433/rebalance?connect_timeout=5"
_BACKEND = pathlib.Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    dsn: str
    seed_path: pathlib.Path
    frontend_dist: pathlib.Path
    pool_min: int
    pool_max: int
    # domain defaults (previously buried as magic numbers in math/screen code)
    tracking_aum_bn: float
    index_total_float_mcap_bn: float
    assumed_free_float_pct: float  # used only when a real float is unknown


def load() -> Settings:
    return Settings(
        dsn=os.environ.get("REBALANCE_DSN", _DEFAULT_DSN),
        seed_path=pathlib.Path(os.environ.get("REBALANCE_SEED", str(_BACKEND / "data" / "seed_public.json"))),
        frontend_dist=pathlib.Path(
            os.environ.get(
                "REBALANCE_FRONTEND_DIST",
                str(
                    _next_existing([
                        _BACKEND / "frontend" / "dist",        # container layout
                        _BACKEND.parent / "frontend" / "dist", # repo layout
                    ])
                    or _BACKEND / "frontend" / "dist"
                ),
            )
        ),
        pool_min=int(os.environ.get("REBALANCE_POOL_MIN", "1")),
        pool_max=int(os.environ.get("REBALANCE_POOL_MAX", "4")),
        tracking_aum_bn=float(os.environ.get("REBALANCE_TRACKING_AUM_BN", "7000.0")),
        index_total_float_mcap_bn=float(os.environ.get("REBALANCE_INDEX_FLOAT_CAP_BN", "48000.0")),
        assumed_free_float_pct=float(os.environ.get("REBALANCE_ASSUMED_FLOAT_PCT", "50.0")),
    )


def _next_existing(paths: list[pathlib.Path]) -> pathlib.Path | None:
    return next((p for p in paths if p.is_dir()), None)
