from __future__ import annotations

from sqlalchemy import select

from fastapi import APIRouter

from ..deps import CurrentUser, DbSession
from ..models import User
from ..schemas import BadgeDefOut, BadgeProgressOut, MeBadgesOut, MemberOut, UserBadgeOut
from ..services import badges as badges_service

router = APIRouter(tags=["badges"])


def _def_out(spec) -> BadgeDefOut:
    return BadgeDefOut(
        key=spec.key,
        name=spec.name,
        description=spec.description,
        icon=spec.icon,
        category=spec.category,
        secret=spec.secret,
        tiers=list(spec.tiers) if spec.tiers else None,
    )


@router.get("/badges", response_model=list[BadgeDefOut])
async def list_badges(_: CurrentUser) -> list[BadgeDefOut]:
    # Full catalog incl. secret defs; the frontend masks secret+unearned as "???".
    return [_def_out(b) for b in badges_service.catalog()]


@router.get("/members", response_model=list[MemberOut])
async def list_members(_: CurrentUser, session: DbSession) -> list[MemberOut]:
    users = (await session.execute(select(User).order_by(User.created_at))).scalars().all()
    earned = await badges_service.earned_for_users(session, [u.id for u in users])
    return [
        MemberOut(
            id=u.id,
            username=u.username,
            is_admin=u.is_admin,
            is_superadmin=u.is_superadmin,
            is_mutemaster=u.is_mutemaster,
            created_at=u.created_at,
            badges=[UserBadgeOut.model_validate(b) for b in earned.get(u.id, [])],
        )
        for u in users
    ]


@router.get("/me/badges", response_model=MeBadgesOut)
async def my_badges(user: CurrentUser, session: DbSession) -> MeBadgesOut:
    earned = (await badges_service.earned_for_users(session, [user.id])).get(user.id, [])
    counts = await badges_service.counts_for_user(session, user)

    tiers_by_key: dict[str, list[int]] = {}
    for b in earned:
        tiers_by_key.setdefault(b.badge_key, []).append(b.tier)

    progress = [
        BadgeProgressOut(
            key=spec.key,
            tiers_earned=sorted(tiers_by_key.get(spec.key, [])),
            count=counts.get(spec.key),
        )
        for spec in badges_service.catalog()
    ]
    return MeBadgesOut(
        earned=[UserBadgeOut.model_validate(b) for b in earned],
        progress=progress,
    )
