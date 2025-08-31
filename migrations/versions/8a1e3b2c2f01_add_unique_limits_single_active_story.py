"""add unique limits: single active story per user (MVP)

Revision ID: 8a1e3b2c2f01
Revises: 7f2e086fd1bc
Create Date: 2025-08-31 00:00:00.000000

"""
from __future__ import annotations

from alembic import op


# revision identifiers, used by Alembic.
revision = "8a1e3b2c2f01"
down_revision = "7f2e086fd1bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Один пользователь не может состоять более чем в одной очереди одновременно (MVP)
    op.create_unique_constraint(
        "uq_queue_entries_user_single_story", "queue_entries", ["user_id"]
    )
    # Защита от дублирования участия в одной истории
    op.create_unique_constraint(
        "uq_queue_entries_story_user", "queue_entries", ["story_id", "user_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_queue_entries_story_user", "queue_entries", type_="unique")
    op.drop_constraint(
        "uq_queue_entries_user_single_story", "queue_entries", type_="unique"
    )
