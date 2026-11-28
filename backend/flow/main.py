"""App assembly: lifespan bootstrap, routers, static SPA mount. Nothing else."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import db, pipeline, repository
from .api import router
from .config import load

log = logging.getLogger("flow.main")


def _bootstrap() -> None:
    """Cold start: schema + seed ingest when the DB is empty. Failures are
    logged and degrade health - never silently swallowed."""
    db.init_schema()
    with db.conn() as c:
        empty = repository.count_instruments(c) == 0
    if empty:
        log.info("empty database - running seed ingest")
        pipeline.run()


def create_app() -> FastAPI:
    settings = load()
    db.set_settings(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            _bootstrap()
        except Exception:  # noqa: BLE001 - a cold DB must not stop the app serving
            log.exception("bootstrap failed - serving degraded until next ingest")
        yield
        db.close_pool()

    app = FastAPI(title="rebalance-flow", version="2.0.0",
                  description="Open-data index rebalance flow estimator (public data only)",
                  lifespan=lifespan)
    app.include_router(router)
    if settings.frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=str(settings.frontend_dist), html=True), name="spa")
    return app


app = create_app()
