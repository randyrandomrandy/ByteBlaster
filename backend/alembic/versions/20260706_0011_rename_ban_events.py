"""event_sounds: rename user_kicked/user_unkicked -> user_banned/user_unbanned

The events are triggered by the ban/unban flow, so the canonical keys are
renamed to match. Row rename preserves any configured sound.

Revision ID: 0011
Revises: 0010
Create Date: 2026-07-06

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op


revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _rename(old: str, new: str) -> None:
    """Rename event_type old->new, collision-safe.

    If the app already booted with the new keys, ``load()`` will have created an
    (unset) ``new`` row alongside the legacy ``old`` row. A plain UPDATE would
    then violate the PK. So: carry any configured sound from old to new, drop the
    legacy row, and finally rename when no ``new`` row exists yet.
    """
    op.execute(
        f"UPDATE event_sounds AS n SET sound_id = o.sound_id "
        f"FROM event_sounds AS o "
        f"WHERE n.event_type = '{new}' AND o.event_type = '{old}' "
        f"AND n.sound_id IS NULL AND o.sound_id IS NOT NULL"
    )
    op.execute(f"DELETE FROM event_sounds WHERE event_type = '{old}'")
    op.execute(
        f"UPDATE event_sounds SET event_type = '{new}' WHERE event_type = '{old}'"
    )


def upgrade() -> None:
    _rename("user_kicked", "user_banned")
    _rename("user_unkicked", "user_unbanned")


def downgrade() -> None:
    _rename("user_banned", "user_kicked")
    _rename("user_unbanned", "user_unkicked")
