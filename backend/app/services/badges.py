"""Badge / achievement engine.

Badges are **code-defined** in ``REGISTRY`` (no per-definition DB rows); earning
one inserts a row into ``user_badges``. A ``UniqueConstraint(user_id, badge_key,
tier)`` makes awarding idempotent, so entry points can be called on every action
without dedup logic.

Milestone counts only consider events at/after the badge epoch (``badge_state``)
so pre-existing data doesn't retroactively grant badges. Membership age
(``veteran``) intentionally uses ``created_at`` — age is age, not a farmable
action.

Each entry point commits its own inserts, then broadcasts a ``WsBadgeEarnedEvent``
per newly earned badge (mirrors the broadcast-from-service pattern in
``services/global_mute.py``).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import BadgeState, Play, Sound, User, UserBadge, UserCounter, sound_favorites
from ..schemas import WsBadgeEarnedEvent
from ..ws.manager import manager


@dataclass(frozen=True)
class BadgeSpec:
    key: str
    name: str
    description: str
    icon: str
    category: str
    secret: bool = False
    # Thresholds per tier (index 0 = tier 1). None for one-shot badges.
    tiers: tuple[int, ...] | None = None


# --- Registry -------------------------------------------------------------

TIERED: tuple[BadgeSpec, ...] = (
    BadgeSpec("uploader", "Uploader", "Add sounds to the board.", "cloud-upload",
              "uploads", tiers=(1, 10, 50, 100)),
    BadgeSpec("selector", "Selector", "Play sounds.", "play-circle",
              "plays", tiers=(1, 100, 1000, 5000, 10000)),
    BadgeSpec("crowd_pleaser", "Crowd Pleaser", "Get your sounds played by others.",
              "account-heart", "popularity", tiers=(10, 100, 1000, 10000)),
    BadgeSpec("beloved", "Beloved", "Get your sounds favorited by others.", "heart",
              "popularity", tiers=(1, 10, 50)),
    BadgeSpec("curator", "Curator", "Favorite sounds you love.", "bookmark",
              "social", tiers=(1, 10, 50)),
    BadgeSpec("applauded", "Applauded", "Collect upvotes on your plays.", "thumb-up",
              "social", tiers=(1, 25, 100)),
    BadgeSpec("judge", "Judge", "Cast votes on plays.", "scale-balance",
              "social", tiers=(1, 25, 100)),
    BadgeSpec("veteran", "Veteran", "Stick around.", "shield-account",
              "tenure", tiers=(1, 7, 30, 365)),  # thresholds in days
)

ONESHOT: tuple[BadgeSpec, ...] = (
    BadgeSpec("kill_switch", "Kill Switch", "Hit stop-all to kill every sound.",
              "stop-circle", "special"),
    BadgeSpec("silencer", "Silencer", "Mute everyone with a global mute.",
              "volume-off", "special"),
    # Secret — hidden in the catalog until earned.
    BadgeSpec("night_owl", "Night Owl", "Play a sound in the dead of night (02:00–05:00).",
              "weather-night", "secret", secret=True),
    BadgeSpec("combo", "Combo", "Fire 10 plays within a single minute.", "fire",
              "secret", secret=True),
    BadgeSpec("narcissist", "Narcissist", "Favorite one of your own sounds.",
              "emoticon-cool", "secret", secret=True),
    BadgeSpec("contrarian", "Contrarian", "Cast your first downvote.", "thumb-down",
              "secret", secret=True),
    BadgeSpec("tastemaker", "Tastemaker", "Have one sound played by 5+ different people.",
              "star", "secret", secret=True),
)

REGISTRY: tuple[BadgeSpec, ...] = TIERED + ONESHOT
BY_KEY: dict[str, BadgeSpec] = {b.key: b for b in REGISTRY}


def catalog() -> list[BadgeSpec]:
    return list(REGISTRY)


# --- Epoch ----------------------------------------------------------------

_epoch: datetime | None = None


async def _get_epoch(session: AsyncSession) -> datetime:
    global _epoch
    if _epoch is None:
        row = (await session.execute(select(BadgeState.epoch).limit(1))).scalar_one_or_none()
        # Fallback: if the seed row is somehow missing, treat "now" as epoch so we
        # never retroactively award from historical rows.
        _epoch = row or datetime.now(tz=UTC)
    return _epoch


# --- Award primitives -----------------------------------------------------

async def _award(
    session: AsyncSession, user: User, spec: BadgeSpec, tier: int
) -> WsBadgeEarnedEvent | None:
    """Insert one badge row; return an event iff it was newly earned."""
    stmt = (
        pg_insert(UserBadge)
        .values(user_id=user.id, badge_key=spec.key, tier=tier)
        .on_conflict_do_nothing(constraint="uq_user_badge")
        .returning(UserBadge.id)
    )
    inserted = (await session.execute(stmt)).first()
    if inserted is None:
        return None
    return WsBadgeEarnedEvent(
        user_id=user.id,
        username=user.username,
        badge_key=spec.key,
        badge_name=spec.name,
        tier=tier,
        icon=spec.icon,
        secret=spec.secret,
        at=datetime.now(tz=UTC),
    )


async def _award_tiers(
    session: AsyncSession, user: User, spec: BadgeSpec, count: int
) -> list[WsBadgeEarnedEvent]:
    assert spec.tiers is not None
    events: list[WsBadgeEarnedEvent] = []
    for idx, threshold in enumerate(spec.tiers):
        if count >= threshold:
            ev = await _award(session, user, spec, idx + 1)
            if ev is not None:
                events.append(ev)
    return events


async def _commit_and_broadcast(
    session: AsyncSession, events: list[WsBadgeEarnedEvent | None]
) -> None:
    real = [e for e in events if e is not None]
    if not real:
        return
    await session.commit()
    for ev in real:
        await manager.broadcast(ev)
    # Fire the configured "badge earned" sound once per commit with new badges.
    from . import event_sounds
    await event_sounds.emit("badge_earned")


# --- Count helpers (epoch-filtered) ---------------------------------------

async def _count_uploads(session: AsyncSession, user_id: int, epoch: datetime) -> int:
    return (await session.execute(
        select(func.count(Sound.id)).where(
            Sound.uploaded_by_user_id == user_id, Sound.created_at >= epoch
        )
    )).scalar_one()


async def _count_plays_by(session: AsyncSession, user_id: int, epoch: datetime) -> int:
    return (await session.execute(
        select(func.count(Play.id)).where(
            Play.played_by_user_id == user_id, Play.played_at >= epoch
        )
    )).scalar_one()


async def _count_plays_of_others(session: AsyncSession, owner_id: int, epoch: datetime) -> int:
    return (await session.execute(
        select(func.count(Play.id))
        .join(Sound, Sound.id == Play.sound_id)
        .where(
            Sound.uploaded_by_user_id == owner_id,
            Play.played_by_user_id != owner_id,
            Play.played_at >= epoch,
        )
    )).scalar_one()


async def _count_favorites_received(session: AsyncSession, owner_id: int, epoch: datetime) -> int:
    return (await session.execute(
        select(func.count())
        .select_from(sound_favorites)
        .join(Sound, Sound.id == sound_favorites.c.sound_id)
        .where(
            Sound.uploaded_by_user_id == owner_id,
            sound_favorites.c.user_id != owner_id,
            sound_favorites.c.created_at >= epoch,
        )
    )).scalar_one()


async def _count_favorites_given(session: AsyncSession, user_id: int, epoch: datetime) -> int:
    return (await session.execute(
        select(func.count())
        .select_from(sound_favorites)
        .where(
            sound_favorites.c.user_id == user_id,
            sound_favorites.c.created_at >= epoch,
        )
    )).scalar_one()


async def _has_tastemaker_sound(session: AsyncSession, owner_id: int, epoch: datetime) -> bool:
    row = (await session.execute(
        select(Play.sound_id)
        .join(Sound, Sound.id == Play.sound_id)
        .where(Sound.uploaded_by_user_id == owner_id, Play.played_at >= epoch)
        .group_by(Play.sound_id)
        .having(func.count(func.distinct(Play.played_by_user_id)) >= 5)
        .limit(1)
    )).first()
    return row is not None


def _veteran_days(user: User) -> int:
    created = user.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return (datetime.now(tz=UTC) - created).days


async def _bump_counter(session: AsyncSession, user_id: int, column: str) -> int:
    """Upsert-increment one integer counter column; return the new value."""
    col = getattr(UserCounter, column)
    stmt = (
        pg_insert(UserCounter)
        .values(user_id=user_id, **{column: 1})
        .on_conflict_do_update(index_elements=["user_id"], set_={column: col + 1})
        .returning(col)
    )
    return (await session.execute(stmt)).scalar_one()


# --- Entry points (call after the caller's own commit) --------------------

async def on_play(session: AsyncSession, user: User) -> None:
    epoch = await _get_epoch(session)
    events: list[WsBadgeEarnedEvent | None] = []

    plays = await _count_plays_by(session, user.id, epoch)
    events += await _award_tiers(session, user, BY_KEY["selector"], plays)

    events += await _award_tiers(session, user, BY_KEY["veteran"], _veteran_days(user))

    if datetime.now(tz=UTC).hour in (2, 3, 4):
        events.append(await _award(session, user, BY_KEY["night_owl"], 0))

    recent = (await session.execute(
        select(func.count(Play.id)).where(
            Play.played_by_user_id == user.id,
            Play.played_at >= datetime.now(tz=UTC) - timedelta(seconds=60),
        )
    )).scalar_one()
    if recent >= 10:
        events.append(await _award(session, user, BY_KEY["combo"], 0))

    await _commit_and_broadcast(session, events)


async def on_sound_played_for_owner(
    session: AsyncSession, owner_id: int, player_id: int
) -> None:
    if owner_id == player_id:
        return
    owner = await session.get(User, owner_id)
    if owner is None:
        return
    epoch = await _get_epoch(session)
    events: list[WsBadgeEarnedEvent | None] = []

    plays = await _count_plays_of_others(session, owner_id, epoch)
    events += await _award_tiers(session, owner, BY_KEY["crowd_pleaser"], plays)

    if await _has_tastemaker_sound(session, owner_id, epoch):
        events.append(await _award(session, owner, BY_KEY["tastemaker"], 0))

    await _commit_and_broadcast(session, events)


async def on_upload(session: AsyncSession, user: User) -> None:
    epoch = await _get_epoch(session)
    count = await _count_uploads(session, user.id, epoch)
    events = await _award_tiers(session, user, BY_KEY["uploader"], count)
    await _commit_and_broadcast(session, list(events))


async def on_favorite(session: AsyncSession, user: User, sound: Sound) -> None:
    epoch = await _get_epoch(session)
    events: list[WsBadgeEarnedEvent | None] = []

    given = await _count_favorites_given(session, user.id, epoch)
    events += await _award_tiers(session, user, BY_KEY["curator"], given)

    if sound.uploaded_by_user_id == user.id:
        events.append(await _award(session, user, BY_KEY["narcissist"], 0))
    else:
        owner = await session.get(User, sound.uploaded_by_user_id)
        if owner is not None:
            received = await _count_favorites_received(session, owner.id, epoch)
            events += await _award_tiers(session, owner, BY_KEY["beloved"], received)

    await _commit_and_broadcast(session, events)


async def on_vote(
    session: AsyncSession, voter: User, play_owner_id: int, direction: str
) -> None:
    events: list[WsBadgeEarnedEvent | None] = []

    cast = await _bump_counter(session, voter.id, "votes_cast")
    events += await _award_tiers(session, voter, BY_KEY["judge"], cast)

    if direction == "down":
        events.append(await _award(session, voter, BY_KEY["contrarian"], 0))

    if direction == "up" and play_owner_id != voter.id:
        owner = await session.get(User, play_owner_id)
        if owner is not None:
            received = await _bump_counter(session, owner.id, "upvotes_received")
            events += await _award_tiers(session, owner, BY_KEY["applauded"], received)

    await _commit_and_broadcast(session, events)


async def award_one_shot(session: AsyncSession, user: User, key: str) -> None:
    ev = await _award(session, user, BY_KEY[key], 0)
    await _commit_and_broadcast(session, [ev])


# --- Read helpers (for routers) -------------------------------------------

async def earned_for_users(
    session: AsyncSession, user_ids: list[int]
) -> dict[int, list[UserBadge]]:
    if not user_ids:
        return {}
    rows = (await session.execute(
        select(UserBadge)
        .where(UserBadge.user_id.in_(user_ids))
        .order_by(UserBadge.earned_at)
    )).scalars().all()
    out: dict[int, list[UserBadge]] = {uid: [] for uid in user_ids}
    for b in rows:
        out.setdefault(b.user_id, []).append(b)
    return out


async def counts_for_user(session: AsyncSession, user: User) -> dict[str, int]:
    """Current progress count per count-based badge key (for own profile)."""
    epoch = await _get_epoch(session)
    counter = await session.get(UserCounter, user.id)
    return {
        "uploader": await _count_uploads(session, user.id, epoch),
        "selector": await _count_plays_by(session, user.id, epoch),
        "crowd_pleaser": await _count_plays_of_others(session, user.id, epoch),
        "beloved": await _count_favorites_received(session, user.id, epoch),
        "curator": await _count_favorites_given(session, user.id, epoch),
        "applauded": counter.upvotes_received if counter else 0,
        "judge": counter.votes_cast if counter else 0,
        "veteran": _veteran_days(user),
    }
