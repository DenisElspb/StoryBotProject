"""add_genre_to_stories

Revision ID: b6aed521509a
Revises: dbdb272db786
Create Date: 2025-10-05 13:08:32.937444

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b6aed521509a"
down_revision = "dbdb272db786"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем поле genre в таблицу stories
    op.add_column(
        "stories",
        sa.Column(
            "genre", sa.String(length=50), nullable=False, server_default="fantasy"
        ),
    )


def downgrade() -> None:
    # Удаляем поле genre из таблицы stories
    op.drop_column("stories", "genre")
