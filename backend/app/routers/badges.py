from __future__ import annotations

from sqlalchemy import select

from fastapi import APIRouter, HTTPException, status

from ..deps import CurrentUser, DbSession, SettingsDep
from ..models import User, UserBadge
from ..schemas import (
    BadgeActionIn,
    BadgeDefOut,
    BadgeProgressOut,
    MeBadgesOut,
    MemberOut,
    UserBadgeOut,
)
from ..services import badges as badges_service, ratelimit

router = APIRouter(tags=["badges"])


def _def_out(spec, first_names: dict[str, str]) -> BadgeDefOut:
    return BadgeDefOut(
        key=spec.key,
        name=spec.name,
        description=spec.description,
        icon=spec.icon,
        category=spec.category,
        secret=spec.secret,
        tiers=list(spec.tiers) if spec.tiers else None,
        first_earner=first_names.get(spec.key),
    )


def _badge_out(b: UserBadge, firsts: dict[tuple[str, int], int]) -> UserBadgeOut:
    return UserBadgeOut(
        badge_key=b.badge_key,
        tier=b.tier,
        earned_at=b.earned_at,
        is_first=firsts.get((b.badge_key, b.tier)) == b.user_id,
    )


def _visible_specs(settings: SettingsDep):
    specs = badges_service.catalog()
    if settings.ai_badges_enabled:
        return specs
    return [spec for spec in specs if spec.key not in badges_service.AI_BADGE_KEYS]


def _visible_earned(earned: list[UserBadge], settings: SettingsDep) -> list[UserBadge]:
    if settings.ai_badges_enabled:
        return earned
    return [badge for badge in earned if badge.badge_key not in badges_service.AI_BADGE_KEYS]


@router.get("/badges", response_model=list[BadgeDefOut])
async def list_badges(
    _: CurrentUser, session: DbSession, settings: SettingsDep
) -> list[BadgeDefOut]:
    first_names = await badges_service.first_earner_names(session)
    return [_def_out(b, first_names) for b in _visible_specs(settings)]


@router.post("/badges/action", status_code=status.HTTP_204_NO_CONTENT)
async def report_action(
    body: BadgeActionIn,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> None:
    """Record a client-only action (skin/mute) that can grant a badge.

    Forging is pointless: the underlying state is idempotent (skin bitmask /
    one-shot), so replaying does nothing. Rate limiting just caps spam.
    """
    retry_in = ratelimit.check(
        "badge_action",
        user.id,
        settings.rate_limit_badge_action,
        settings.rate_limit_badge_action_window_seconds,
        exempt=user.is_superadmin,
    )
    if retry_in is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Slow down — try again in {retry_in}s.",
        )
    if body.action == "skin_used":
        assert body.skin is not None  # enforced by schema validator
        await badges_service.on_skin_used(session, user, body.skin)
    elif body.action == "hack_used":
        await badges_service.on_hack_used(session, user)
    elif body.action == "secret":
        assert body.badge is not None  # enforced by schema validator
        await badges_service.award_one_shot(session, user, body.badge)
    else:  # mute_used
        await badges_service.on_mute_used(session, user)


@router.get("/members", response_model=list[MemberOut])
async def list_members(
    _: CurrentUser, session: DbSession, settings: SettingsDep
) -> list[MemberOut]:
    users = (await session.execute(select(User).order_by(User.created_at))).scalars().all()
    earned = await badges_service.earned_for_users(session, [u.id for u in users])
    firsts = await badges_service.first_earners(session)
    return [
        MemberOut(
            id=u.id,
            username=u.username,
            is_admin=u.is_admin,
            is_superadmin=u.is_superadmin,
            is_mutemaster=u.is_mutemaster,
            is_banmaster=u.is_banmaster,
            created_at=u.created_at,
            badges=[
                _badge_out(b, firsts)
                for b in _visible_earned(earned.get(u.id, []), settings)
            ],
        )
        for u in users
    ]


@router.get("/me/badges", response_model=MeBadgesOut)
async def my_badges(
    user: CurrentUser, session: DbSession, settings: SettingsDep
) -> MeBadgesOut:
    earned = _visible_earned(
        (await badges_service.earned_for_users(session, [user.id])).get(user.id, []),
        settings,
    )
    counts = await badges_service.counts_for_user(session, user)
    firsts = await badges_service.first_earners(session)

    tiers_by_key: dict[str, list[int]] = {}
    for b in earned:
        tiers_by_key.setdefault(b.badge_key, []).append(b.tier)

    progress = [
        BadgeProgressOut(
            key=spec.key,
            tiers_earned=sorted(tiers_by_key.get(spec.key, [])),
            count=counts.get(spec.key),
        )
        for spec in _visible_specs(settings)
    ]
    return MeBadgesOut(
        earned=[_badge_out(b, firsts) for b in earned],
        progress=progress,
    )
