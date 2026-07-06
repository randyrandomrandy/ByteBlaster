"""Configurable per-event sounds.

Superadmin maps a system event (user banned/unbanned, badge earned, user
online/offline) to a Sound; the server broadcasts a lightweight ``event_sound``
WS event so every client plays it. ``sound_id = NULL`` disables the event.

The active config is cached in-process so presence hooks in the WS manager
(which have no DB session) can fire without a query. The cache is loaded at
startup and invalidated on every write. Single-worker office deployment: one
process, one cache (mirrors ``services/global_mute.py``).
"""
from __future__ import annotations

import logging
import time
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import EventSound

log = logging.getLogger(__name__)

# Canonical event keys. Frontend maps these to friendly labels.
EVENT_TYPES: tuple[str, ...] = (
    "user_banned",
    "user_unbanned",
    "badge_earned",
    "user_online",
    "user_offline",
)

# event_type -> sound_id (None = unset). Loaded by load(); kept in sync by set_cache().
_cache: dict[str, int | None] = {et: None for et in EVENT_TYPES}

# Anti-spam: minimum seconds between two broadcasts of the SAME event.
# Stops F5-reload storms (offline/online per reconnect) flooding every client.
EMIT_COOLDOWN_SECONDS = 5.0
# event_type -> last broadcast time (time.monotonic()). Single-worker, in-process.
_last_emit: dict[str, float] = {}


def _sound_url(sound_id: int) -> str:
    # Same immutable file endpoint the play flow uses.
    return f"/api/sounds/{sound_id}/file"


async def load(session: AsyncSession) -> None:
    """Load config into the cache and create any missing rows (startup)."""
    rows = (await session.execute(select(EventSound))).scalars().all()
    existing = {r.event_type: r.sound_id for r in rows}
    for et in EVENT_TYPES:
        if et not in existing:
            await session.execute(
                pg_insert(EventSound)
                .values(event_type=et, sound_id=None)
                .on_conflict_do_nothing(index_elements=["event_type"])
            )
            existing[et] = None
    await session.commit()
    for et in EVENT_TYPES:
        _cache[et] = existing.get(et)


def set_cache(event_type: str, sound_id: int | None) -> None:
    _cache[event_type] = sound_id


async def emit(event_type: str) -> None:
    """Broadcast the configured sound for ``event_type`` if one is set.

    Never raises: a failure here must not break the triggering action.
    Global mute suppresses event sounds too.
    """
    try:
        sound_id = _cache.get(event_type)
        if sound_id is None:
            return
        # Per-event cooldown. Check + stamp before any await so concurrent
        # emits on the event loop can't slip past (no true parallelism here).
        now = time.monotonic()
        last = _last_emit.get(event_type)
        if last is not None and now - last < EMIT_COOLDOWN_SECONDS:
            return
        _last_emit[event_type] = now
        from . import global_mute
        if global_mute.state().active:
            return
        from ..schemas import WsEventSoundEvent
        from ..ws.manager import manager

        await manager.broadcast(
            WsEventSoundEvent(
                event_type=event_type,
                sound_url=_sound_url(sound_id),
                at=datetime.now(tz=UTC),
            )
        )
    except Exception:  # noqa: BLE001
        log.exception("event_sounds.emit failed for %s", event_type)
