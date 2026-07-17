"""index plays.sound_id for total play counts

Revision ID: 0014
Revises: 0013
Create Date: 2026-07-14

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op


revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_plays_sound_id", "plays", ["sound_id"])


def downgrade() -> None:
    op.drop_index("ix_plays_sound_id", table_name="plays")
