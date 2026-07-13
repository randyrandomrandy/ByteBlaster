from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from .config import get_settings
from .routers import (
    badges,
    categories,
    editor,
    event_sounds,
    explore,
    global_mute,
    me,
    plays,
    sounds,
    stats,
    tags,
    users,
)
from .db import SessionLocal
from .services import badges as badges_service
from .services import ban as ban_service
from .services import event_sounds as event_sounds_service
from .services import scheduled_badges
from .ws import router as ws_router


def _operation_id(route: APIRoute) -> str:
    # Produces clean SDK function names like "getMe" instead of FastAPI's default.
    return route.name


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Re-arm auto-unban tasks for bans that outlived a backend restart.
    await ban_service.reschedule_all()
    # Load configured event→sound mappings into the in-memory cache.
    async with SessionLocal() as session:
        await event_sounds_service.load(session)
    # Retroactively grant historically-earned count badges (idempotent, silent).
    async with SessionLocal() as session:
        await badges_service.backfill_all(session)
    scheduled_badges.start()
    try:
        yield
    finally:
        await scheduled_badges.stop()


settings = get_settings()

app = FastAPI(
    title="ByteBlaster API",
    version="0.1.0",
    generate_unique_id_function=_operation_id,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(me.router, prefix="/api")
app.include_router(sounds.router, prefix="/api")
app.include_router(plays.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(tags.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(explore.router, prefix="/api")
app.include_router(global_mute.router, prefix="/api")
app.include_router(editor.router, prefix="/api")
app.include_router(badges.router, prefix="/api")
app.include_router(event_sounds.router, prefix="/api")
app.include_router(ws_router.router)


@app.get("/healthz")
async def health() -> dict[str, str]:
    return {"status": "ok"}
