"""Модель очереди участников для истории."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .story import Story
    from .user import User


class QueueEntry(TimestampMixin, Base):
    __tablename__ = "queue_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, index=True)

    story: Mapped["Story"] = relationship(back_populates="queue_entries")
    user: Mapped["User"] = relationship(back_populates="queue_entries")
