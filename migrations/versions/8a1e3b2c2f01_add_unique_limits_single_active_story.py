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
    # Для совместимости с SQLite используем batch_alter_table
    with op.batch_alter_table("queue_entries", schema=None) as batch_op:
        # Один пользователь не может состоять более чем в одной очереди (MVP)
        batch_op.create_unique_constraint(
            "uq_queue_entries_user_single_story", ["user_id"]
        )
        # Защита от дублирования участия в одной истории
        batch_op.create_unique_constraint(
            "uq_queue_entries_story_user", ["story_id", "user_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("queue_entries", schema=None) as batch_op:
        batch_op.drop_constraint("uq_queue_entries_story_user", type_="unique")
        batch_op.drop_constraint("uq_queue_entries_user_single_story", type_="unique")
