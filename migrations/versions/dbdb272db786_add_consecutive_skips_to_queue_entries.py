"""add_consecutive_skips_to_queue_entries

Revision ID: dbdb272db786
Revises: 8a1e3b2c2f01
Create Date: 2025-10-02 14:09:25.399121

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "dbdb272db786"
down_revision = "8a1e3b2c2f01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Добавить поле consecutive_skips в queue_entries."""
    op.add_column(
        "queue_entries",
        sa.Column(
            "consecutive_skips", sa.Integer(), nullable=False, server_default="0"
        ),
    )


def downgrade() -> None:
    """Удалить поле consecutive_skips из queue_entries."""
    op.drop_column("queue_entries", "consecutive_skips")
