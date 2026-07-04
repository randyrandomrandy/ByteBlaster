"""badges: user_badges + badge_state epoch

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-04

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_badges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("badge_key", sa.String(length=64), nullable=False),
        sa.Column("tier", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "earned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "badge_key", "tier", name="uq_user_badge"),
    )
    op.create_index("ix_user_badges_user", "user_badges", ["user_id"])

    op.create_table(
        "user_counters",
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("votes_cast", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("upvotes_received", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "badge_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "epoch",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    # Seed the single epoch row at migration (deploy) time — no backfill of
    # badges for events that happened before launch.
    op.execute("INSERT INTO badge_state (epoch) VALUES (now())")


def downgrade() -> None:
    op.drop_table("badge_state")
    op.drop_table("user_counters")
    op.drop_index("ix_user_badges_user", table_name="user_badges")
    op.drop_table("user_badges")
