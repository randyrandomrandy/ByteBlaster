"""user_counters: add tallies/masks for feature badges

Adds durable counters for the new curation/sourcing/personalization badges:
tags_created, sounds_edited (tiered) and sources_mask, skins_mask (grouped
one-shots). All default 0 so existing rows are unaffected.

Revision ID: 0012
Revises: 0011
Create Date: 2026-07-06

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_COLUMNS = ("tags_created", "sounds_edited", "sources_mask", "skins_mask")


def upgrade() -> None:
    for col in _COLUMNS:
        op.add_column(
            "user_counters",
            sa.Column(col, sa.Integer(), nullable=False, server_default="0"),
        )


def downgrade() -> None:
    for col in reversed(_COLUMNS):
        op.drop_column("user_counters", col)
