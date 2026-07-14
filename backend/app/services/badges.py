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

from ..models import Play, Sound, User, UserBadge, UserCounter, sound_favorites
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
    BadgeSpec("tagger", "Tagger", "Introduce new tags to the board.", "tag-plus",
              "curation", tiers=(1, 5, 15)),
    BadgeSpec("editor", "Editor", "Edit sounds — re-trim or tweak details.", "content-cut",
              "curation", tiers=(1, 10, 50)),
)

ONESHOT: tuple[BadgeSpec, ...] = (
    BadgeSpec("kill_switch", "Kill Switch", "Hit stop-all to kill every sound.",
              "stop-circle", "special"),
    BadgeSpec("silencer", "Silencer", "Mute everyone with a global mute.",
              "volume-off", "special"),
    BadgeSpec("sourcerer", "Sourcerer", "Add sounds from every source: YouTube, "
              "MyInstants and local.", "source-branch", "sourcing"),
    # Secret — hidden in the catalog until earned.
    BadgeSpec("reaper", "Reaper", "Delete a sound from the board.", "delete-sweep",
              "secret", secret=True),
    BadgeSpec("chameleon", "Chameleon", "Try every theme skin.", "palette",
              "secret", secret=True),
    BadgeSpec("hushed", "Hushed", "Silence your own playback with mute.", "volume-mute",
              "secret", secret=True),
    BadgeSpec("hacker", "Hacker", "Hack the mainframe with the secret key.", "matrix",
              "secret", secret=True),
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
    BadgeSpec("mutual_appreciation", "Mutual Appreciation Society",
              "Favorite somebody's sound after they've favorited one of yours.",
              "handshake", "secret", secret=True),
    BadgeSpec("blink_and_miss_it", "Blink and You'll Miss It",
              "Play a sound no longer than one second.", "timer-sand",
              "secret", secret=True),
    BadgeSpec("resurrection", "Resurrection",
              "Bring back a sound untouched for 30 days.", "restore",
              "secret", secret=True),
    BadgeSpec("copycat", "Copycat",
              "Replay what somebody else just played.", "content-copy",
              "secret", secret=True),
    BadgeSpec("broken_record", "Broken Record",
              "Play the same sound five times in a row.", "repeat",
              "secret", secret=True),
    BadgeSpec("hipster", "Hipster", "Play it before it was cool.",
              "sunglasses", "secret", secret=True),
    BadgeSpec("loved_by_ai", "Loved by AI", "Win the exceptionally selective affection of AI.",
              "robot-love", "special"),
    BadgeSpec("emotional_rollercoaster", "Emotional Rollercoaster",
              "Take AI on an extraordinary emotional journey.", "swap-vertical-circle", "special"),
    BadgeSpec("genre_bender", "Genre Bender",
              "Mix wildly different genres into something brilliant.", "music-clef-treble",
              "special"),
    BadgeSpec("comedy_algorithm_approved", "Comedy Algorithm Approved",
              "Play a sound that passes AI's strict comedy test.", "robot-happy", "special"),
    # Visible easter-egg badges.
    BadgeSpec("party_animal", "Party Animal", "Turn on party mode.", "party-popper",
              "special"),
    BadgeSpec("comeback_kid", "Comeback Kid", "Get banned — and come back.",
              "account-reactivate", "special"),
    # Secret easter-egg badges.
    BadgeSpec("radio_silence", "Radio Silence", "Turn the volume all the way down.",
              "volume-off", "secret", secret=True),
    BadgeSpec("to_eleven", "To Eleven", "Crank the volume to the max.", "volume-high",
              "secret", secret=True),
    BadgeSpec("deep_thought", "Deep Thought", "Set the volume to the answer to everything.",
              "brain", "secret", secret=True),
    BadgeSpec("silent_runner", "Silent Runner", "Fire 10 plays while muted.", "ninja",
              "secret", secret=True),
    BadgeSpec("cheat_code", "Cheat Code", "Enter the ancient sequence.", "gamepad-variant",
              "secret", secret=True),
    BadgeSpec("superhacker", "Superhacker", "Be here at exactly the leetest minute.",
              "laptop", "secret", secret=True),
)

REGISTRY: tuple[BadgeSpec, ...] = TIERED + ONESHOT
BY_KEY: dict[str, BadgeSpec] = {b.key: b for b in REGISTRY}
AI_BADGE_KEYS = frozenset({
    "loved_by_ai",
    "emotional_rollercoaster",
    "genre_bender",
    "comedy_algorithm_approved",
})


def catalog() -> list[BadgeSpec]:
    return list(REGISTRY)


# --- Epoch ----------------------------------------------------------------

# All-time epoch: DB-derived count badges (uploads, plays, favorites, …) are
# counted retroactively over the full history so they're fair to users who were
# active before the badge system existed. UserCounter-based badges (votes, tags,
# edits) can't be retroactive — there's no historical event log for them.
_ALL_TIME = datetime(1970, 1, 1, tzinfo=UTC)

BLINK_MAX_DURATION_MS = 1_000
BROKEN_RECORD_PLAYS = 5
COPYCAT_WINDOW = timedelta(seconds=10)
HIPSTER_LISTENERS = 5
RESURRECTION_IDLE = timedelta(days=30)


async def _get_epoch(session: AsyncSession) -> datetime:
    return _ALL_TIME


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
    # Always commit: entry points also persist counter/mask writes that must
    # survive even when no badge is newly earned this call. Skipping the commit
    # here would roll those pending writes back at request end (counters would
    # never accumulate across separate requests).
    await session.commit()
    real = [e for e in events if e is not None]
    if not real:
        return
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


async def _hipster_for_sound(
    session: AsyncSession, sound_id: int, owner_id: int
) -> User | None:
    """Return the first non-owner listener once a sound has five listeners."""
    listener_count = (await session.execute(
        select(func.count(func.distinct(Play.played_by_user_id))).where(
            Play.sound_id == sound_id
        )
    )).scalar_one()
    if listener_count < HIPSTER_LISTENERS:
        return None

    first_listener_id = (await session.execute(
        select(Play.played_by_user_id)
        .where(
            Play.sound_id == sound_id,
            Play.played_by_user_id != owner_id,
        )
        .order_by(Play.played_at, Play.id)
        .limit(1)
    )).scalar_one_or_none()
    if first_listener_id is None:
        return None
    return await session.get(User, first_listener_id)


async def _has_mutual_appreciation(
    session: AsyncSession, user_id: int, other_user_id: int, favorited_sound_id: int
) -> bool:
    """Whether the current favorite completed a mutual-appreciation pair."""
    current_favorite = sound_favorites.alias("current_favorite")
    current_favorite_at = (
        select(current_favorite.c.created_at)
        .where(
            current_favorite.c.user_id == user_id,
            current_favorite.c.sound_id == favorited_sound_id,
        )
        .scalar_subquery()
    )
    row = (await session.execute(
        select(sound_favorites.c.sound_id)
        .join(Sound, Sound.id == sound_favorites.c.sound_id)
        .where(
            sound_favorites.c.user_id == other_user_id,
            Sound.uploaded_by_user_id == user_id,
            sound_favorites.c.created_at <= current_favorite_at,
        )
        .limit(1)
    )).first()
    return row is not None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _veteran_days(user: User) -> int:
    created = user.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return (datetime.now(tz=UTC) - created).days


async def _bump_counter(session: AsyncSession, user_id: int, column: str, by: int = 1) -> int:
    """Upsert-increment one integer counter column; return the new value."""
    col = getattr(UserCounter, column)
    stmt = (
        pg_insert(UserCounter)
        .values(user_id=user_id, **{column: by})
        .on_conflict_do_update(index_elements=["user_id"], set_={column: col + by})
        .returning(col)
    )
    return (await session.execute(stmt)).scalar_one()


async def _set_mask_bit(session: AsyncSession, user_id: int, column: str, bit: int) -> int:
    """Upsert-OR a bit into an integer bitmask column; return the new mask.

    Idempotent: re-setting an already-set bit leaves the mask unchanged.
    """
    col = getattr(UserCounter, column)
    stmt = (
        pg_insert(UserCounter)
        .values(user_id=user_id, **{column: bit})
        .on_conflict_do_update(index_elements=["user_id"], set_={column: col.op("|")(bit)})
        .returning(col)
    )
    return (await session.execute(stmt)).scalar_one()


# Bit layouts (mirror models.UserCounter docstring).
SOURCE_BITS: dict[str, int] = {"youtube": 1, "myinstants": 2, "local": 4}
SOURCES_ALL = 0b111
SKIN_BITS: dict[str, int] = {"default": 1, "cyber": 2, "pink": 4, "government": 8, "money": 16}
SKINS_ALL = 0b11111


def _qualifies_blink(duration_ms: int | None) -> bool:
    return duration_ms is not None and duration_ms <= BLINK_MAX_DURATION_MS


def _qualifies_copycat(current: Play, previous: Play | None) -> bool:
    if previous is None:
        return False
    gap = _aware(current.played_at) - _aware(previous.played_at)
    return (
        previous.sound_id == current.sound_id
        and previous.played_by_user_id != current.played_by_user_id
        and timedelta(0) <= gap <= COPYCAT_WINDOW
    )


def _qualifies_broken_record(sound_ids: list[int], current_sound_id: int) -> bool:
    return len(sound_ids) == BROKEN_RECORD_PLAYS and all(
        sound_id == current_sound_id for sound_id in sound_ids
    )


def _qualifies_resurrection(
    played_at: datetime, sound_created_at: datetime, previous_played_at: datetime | None
) -> bool:
    last_touch = previous_played_at or sound_created_at
    return _aware(played_at) - _aware(last_touch) >= RESURRECTION_IDLE


# --- Entry points (call after the caller's own commit) --------------------

async def on_play(
    session: AsyncSession, user: User, sound: Sound, play: Play
) -> None:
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

    if _qualifies_blink(sound.duration_ms):
        events.append(await _award(session, user, BY_KEY["blink_and_miss_it"], 0))

    previous = (await session.execute(
        select(Play)
        .where(Play.id < play.id)
        .order_by(Play.id.desc())
        .limit(1)
    )).scalar_one_or_none()
    if _qualifies_copycat(play, previous):
        events.append(await _award(session, user, BY_KEY["copycat"], 0))

    own_recent_sound_ids = (await session.execute(
        select(Play.sound_id)
        .where(
            Play.played_by_user_id == user.id,
            Play.id <= play.id,
        )
        .order_by(Play.id.desc())
        .limit(BROKEN_RECORD_PLAYS)
    )).scalars().all()
    if _qualifies_broken_record(own_recent_sound_ids, sound.id):
        events.append(await _award(session, user, BY_KEY["broken_record"], 0))

    previous_sound_play_at = (await session.execute(
        select(Play.played_at)
        .where(
            Play.sound_id == sound.id,
            Play.id < play.id,
        )
        .order_by(Play.id.desc())
        .limit(1)
    )).scalar_one_or_none()
    if _qualifies_resurrection(play.played_at, sound.created_at, previous_sound_play_at):
        events.append(await _award(session, user, BY_KEY["resurrection"], 0))

    await _commit_and_broadcast(session, events)


async def on_sound_played_for_owner(
    session: AsyncSession, sound_id: int, owner_id: int, player_id: int
) -> None:
    events: list[WsBadgeEarnedEvent | None] = []

    if owner_id != player_id:
        owner = await session.get(User, owner_id)
        if owner is not None:
            epoch = await _get_epoch(session)
            plays = await _count_plays_of_others(session, owner_id, epoch)
            events += await _award_tiers(session, owner, BY_KEY["crowd_pleaser"], plays)

            if await _has_tastemaker_sound(session, owner_id, epoch):
                events.append(await _award(session, owner, BY_KEY["tastemaker"], 0))

    hipster = await _hipster_for_sound(session, sound_id, owner_id)
    if hipster is not None:
        events.append(await _award(session, hipster, BY_KEY["hipster"], 0))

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
        if await _has_mutual_appreciation(
            session, user.id, sound.uploaded_by_user_id, sound.id
        ):
            events.append(await _award(session, user, BY_KEY["mutual_appreciation"], 0))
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


async def on_tag_created(session: AsyncSession, user: User, new_count: int) -> None:
    """``new_count`` = brand-new tag names this user just introduced."""
    if new_count <= 0:
        return
    total = await _bump_counter(session, user.id, "tags_created", by=new_count)
    events = await _award_tiers(session, user, BY_KEY["tagger"], total)
    await _commit_and_broadcast(session, list(events))


async def on_sound_edited(session: AsyncSession, user: User) -> None:
    total = await _bump_counter(session, user.id, "sounds_edited")
    events = await _award_tiers(session, user, BY_KEY["editor"], total)
    await _commit_and_broadcast(session, list(events))


async def on_sound_deleted(session: AsyncSession, user: User) -> None:
    ev = await _award(session, user, BY_KEY["reaper"], 0)
    await _commit_and_broadcast(session, [ev])


async def on_source_import(session: AsyncSession, user: User, source: str) -> None:
    bit = SOURCE_BITS.get(source)
    if bit is None:
        return
    mask = await _set_mask_bit(session, user.id, "sources_mask", bit)
    events: list[WsBadgeEarnedEvent | None] = []
    if mask & SOURCES_ALL == SOURCES_ALL:
        events.append(await _award(session, user, BY_KEY["sourcerer"], 0))
    await _commit_and_broadcast(session, events)


async def on_skin_used(session: AsyncSession, user: User, skin: str) -> None:
    bit = SKIN_BITS.get(skin)
    if bit is None:
        return
    mask = await _set_mask_bit(session, user.id, "skins_mask", bit)
    events: list[WsBadgeEarnedEvent | None] = []
    if mask & SKINS_ALL == SKINS_ALL:
        events.append(await _award(session, user, BY_KEY["chameleon"], 0))
    await _commit_and_broadcast(session, events)


async def on_mute_used(session: AsyncSession, user: User) -> None:
    ev = await _award(session, user, BY_KEY["hushed"], 0)
    await _commit_and_broadcast(session, [ev])


async def on_hack_used(session: AsyncSession, user: User) -> None:
    ev = await _award(session, user, BY_KEY["hacker"], 0)
    await _commit_and_broadcast(session, [ev])


async def backfill_all(session: AsyncSession) -> None:
    """Grant every historically-earned DB-derived badge to all users, silently.

    Run at startup so users active before the badge system (or before a threshold
    change) get what they're owed without waiting for a fresh action. Awards are
    idempotent (uq_user_badge), and we deliberately do NOT broadcast — a boot
    shouldn't spam every client with historical badge notifications.
    """
    epoch = await _get_epoch(session)
    users = (await session.execute(select(User))).scalars().all()
    for u in users:
        await _award_tiers(session, u, BY_KEY["uploader"], await _count_uploads(session, u.id, epoch))
        await _award_tiers(session, u, BY_KEY["selector"], await _count_plays_by(session, u.id, epoch))
        await _award_tiers(session, u, BY_KEY["crowd_pleaser"], await _count_plays_of_others(session, u.id, epoch))
        await _award_tiers(session, u, BY_KEY["beloved"], await _count_favorites_received(session, u.id, epoch))
        await _award_tiers(session, u, BY_KEY["curator"], await _count_favorites_given(session, u.id, epoch))
        await _award_tiers(session, u, BY_KEY["veteran"], _veteran_days(u))
        if await _has_tastemaker_sound(session, u.id, epoch):
            await _award(session, u, BY_KEY["tastemaker"], 0)

    qualifying_sounds = (await session.execute(
        select(Sound.id, Sound.uploaded_by_user_id)
        .join(Play, Play.sound_id == Sound.id)
        .group_by(Sound.id)
        .having(func.count(func.distinct(Play.played_by_user_id)) >= HIPSTER_LISTENERS)
    )).all()
    for sound_id, owner_id in qualifying_sounds:
        hipster = await _hipster_for_sound(session, sound_id, owner_id)
        if hipster is not None:
            await _award(session, hipster, BY_KEY["hipster"], 0)
    await session.commit()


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


async def first_earners(session: AsyncSession) -> dict[tuple[str, int], int]:
    """Map ``(badge_key, tier) -> user_id`` of the earliest earner.

    Derived purely from existing ``user_badges`` rows (earned_at, id as tiebreak),
    so "who was first" is computed retroactively and stays correct without any
    stored pioneer state. Postgres ``DISTINCT ON`` keeps the first row per group.
    """
    rows = (await session.execute(
        select(UserBadge.badge_key, UserBadge.tier, UserBadge.user_id)
        .order_by(UserBadge.badge_key, UserBadge.tier, UserBadge.earned_at, UserBadge.id)
        .distinct(UserBadge.badge_key, UserBadge.tier)
    )).all()
    return {(bk, tier): uid for bk, tier, uid in rows}


async def first_earner_names(session: AsyncSession) -> dict[str, str]:
    """Map ``badge_key -> username`` of the first person to unlock it (any tier)."""
    rows = (await session.execute(
        select(UserBadge.badge_key, User.username)
        .join(User, User.id == UserBadge.user_id)
        .order_by(UserBadge.badge_key, UserBadge.earned_at, UserBadge.id)
        .distinct(UserBadge.badge_key)
    )).all()
    return {bk: username for bk, username in rows}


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
        "tagger": counter.tags_created if counter else 0,
        "editor": counter.sounds_edited if counter else 0,
    }
