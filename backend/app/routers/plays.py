from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..config import Settings, get_settings
from ..deps import ActiveUser, CurrentUser, DbSession
from ..models import Play, Sound, User
from ..schemas import PlayOut, WsPlayEvent
from ..services import ratelimit
from ..ws.manager import manager


def _check_rate_limit(user: User, settings: Settings) -> None:
    window = settings.rate_limit_window_seconds
    retry_in = ratelimit.check(
        "play", user.id, settings.rate_limit_plays, window, exempt=user.is_superadmin
    )
    if retry_in is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit: max {settings.rate_limit_plays} plays per {window}s. Try again in {retry_in}s.",
            headers={"Retry-After": str(retry_in)},
        )


router = APIRouter(tags=["plays"])


def _to_out(play: Play) -> PlayOut:
    return PlayOut(
        id=play.id,
        sound_id=play.sound_id,
        sound_display_name=play.sound.display_name,
        played_by_user_id=play.played_by_user_id,
        played_by_username=play.user.username,
        played_at=play.played_at,
    )


@router.post("/sounds/{sound_id}/play", response_model=PlayOut, status_code=status.HTTP_201_CREATED)
async def play_sound(
    sound_id: int,
    user: ActiveUser,
    session: DbSession,
    settings: Settings = Depends(get_settings),
) -> PlayOut:
    from ..services import global_mute

    if global_mute.state().active and not user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Sounds are globally muted.",
        )
    _check_rate_limit(user, settings)
    sound = await session.get(Sound, sound_id)
    if sound is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    play = Play(sound_id=sound_id, played_by_user_id=user.id)
    session.add(play)
    await session.commit()
    await session.refresh(play, attribute_names=["sound", "user"])
    play_count = (
        await session.execute(
            select(func.count()).select_from(Play).where(Play.sound_id == sound_id)
        )
    ).scalar_one()

    out = _to_out(play)
    await manager.broadcast(
        WsPlayEvent(
            play_id=play.id,
            sound_id=sound.id,
            play_count=play_count,
            sound_url=f"/api/sounds/{sound.id}/file",
            display_name=sound.display_name,
            by=user.username,
            at=play.played_at,
        )
    )
    from ..services import votes

    votes.register_play(play.id)

    from ..services import ai_badges, badges

    await badges.on_play(session, user, sound, play)
    await badges.on_sound_played_for_owner(
        session, sound.id, sound.uploaded_by_user_id, user.id
    )
    await ai_badges.on_play(session, user, sound)
    return out


@router.get("/plays", response_model=list[PlayOut])
async def list_plays(
    _: CurrentUser,
    session: DbSession,
    limit: int = Query(50, ge=1, le=500),
) -> list[PlayOut]:
    result = await session.execute(
        select(Play)
        .options(selectinload(Play.sound), selectinload(Play.user))
        .order_by(Play.played_at.desc())
        .limit(limit)
    )
    return [_to_out(p) for p in result.scalars().all()]
