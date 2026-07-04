from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..deps import AdminUser, DbSession, SuperadminUser
from ..models import EventSound, Sound
from ..schemas import EventSoundOut, EventSoundSetIn
from ..services import event_sounds

router = APIRouter(prefix="/event-sounds", tags=["event-sounds"])


@router.get("", response_model=list[EventSoundOut])
async def list_event_sounds(_: AdminUser, session: DbSession) -> list[EventSoundOut]:
    """Read the current event→sound mapping. Admin and superadmin may read."""
    rows = (
        await session.execute(
            select(EventSound.event_type, EventSound.sound_id, Sound.display_name)
            .select_from(EventSound)
            .outerjoin(Sound, Sound.id == EventSound.sound_id)
        )
    ).all()
    by_type = {et: (sid, name) for et, sid, name in rows}
    out: list[EventSoundOut] = []
    for et in event_sounds.EVENT_TYPES:
        sid, name = by_type.get(et, (None, None))
        out.append(EventSoundOut(event_type=et, sound_id=sid, sound_display_name=name))
    return out


@router.put("/{event_type}", response_model=EventSoundOut)
async def set_event_sound(
    event_type: str, body: EventSoundSetIn, _: SuperadminUser, session: DbSession
) -> EventSoundOut:
    """Set or unset (sound_id=null) the sound for an event. Superadmin only."""
    if event_type not in event_sounds.EVENT_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown event type.")

    display_name: str | None = None
    if body.sound_id is not None:
        sound = await session.get(Sound, body.sound_id)
        if sound is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sound not found.")
        display_name = sound.display_name

    await session.execute(
        pg_insert(EventSound)
        .values(event_type=event_type, sound_id=body.sound_id)
        .on_conflict_do_update(index_elements=["event_type"], set_={"sound_id": body.sound_id})
    )
    await session.commit()
    event_sounds.set_cache(event_type, body.sound_id)
    return EventSoundOut(
        event_type=event_type, sound_id=body.sound_id, sound_display_name=display_name
    )
