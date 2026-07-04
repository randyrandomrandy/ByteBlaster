"""case-insensitive unique username — block claiming a name already in use

Revision ID: 0008
Revises: 0007
Create Date: 2026-07-04

Enforces uniqueness on lower(username) so "Alice"/"alice" cannot both be
claimed and the check-then-insert race in /me/claim is caught by the DB.
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # NOTE: fails if pre-existing case-insensitive duplicate usernames exist.
    # Resolve those rows before migrating (none expected in normal data).
    op.create_index(
        "uq_users_username_lower",
        "users",
        [sa.text("lower(username)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_users_username_lower", table_name="users")
