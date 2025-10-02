"""Модель очереди участников для истории."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .story import Story
    from .user import User


class QueueEntry(TimestampMixin, Base):
    __tablename__ = "queue_entries"
    __table_args__ = (
        # Один пользователь не может находиться более чем в одной очереди
        # одновременно (MVP)
        UniqueConstraint(
            "user_id",
            name="uq_queue_entries_user_single_story",
        ),
        # Защита от дубликатов участия в одной и той же истории
        UniqueConstraint(
            "story_id",
            "user_id",
            name="uq_queue_entries_story_user",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, index=True)
    # Счетчик подряд пропущенных ходов (для автоисключения после 3 пропусков)
    consecutive_skips: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )

    story: Mapped["Story"] = relationship(back_populates="queue_entries")
    user: Mapped["User"] = relationship(back_populates="queue_entries")
