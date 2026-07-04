"""event_sounds: configurable per-event sound mapping

Revision ID: 0010
Revises: 0009
Create Date: 2026-07-04

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "event_sounds",
        sa.Column("event_type", sa.String(length=40), primary_key=True),
        sa.Column(
            "sound_id",
            sa.Integer(),
            sa.ForeignKey("sounds.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("event_sounds")
