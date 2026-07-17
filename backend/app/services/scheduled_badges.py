"""Lifecycle and timing for badges evaluated on a daily schedule."""
from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from datetime import UTC, datetime, time, timedelta

from ..config import get_settings
from . import ai_badges

logger = logging.getLogger(__name__)
_task: asyncio.Task[None] | None = None


async def _daily_loop() -> None:
    while True:
        now = datetime.now(tz=UTC)
        next_midnight = datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=UTC)
        await asyncio.sleep((next_midnight - now).total_seconds())
        try:
            await ai_badges.evaluate_day(next_midnight - timedelta(days=1), next_midnight)
        except Exception:
            logger.exception("Scheduled badge evaluation failed")


def start() -> None:
    global _task
    settings = get_settings()
    if settings.ai_enabled and settings.ai_model and (_task is None or _task.done()):
        _task = asyncio.create_task(_daily_loop())


async def stop() -> None:
    global _task
    if _task is not None:
        _task.cancel()
        with suppress(asyncio.CancelledError):
            await _task
        _task = None
