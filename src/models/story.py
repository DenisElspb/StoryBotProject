"""Модель истории."""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin
from src.models.enums import StoryStatus

if TYPE_CHECKING:
    from .group import Group
    from .step import Step
    from .queue import QueueEntry


class Story(TimestampMixin, Base):
    __tablename__ = "stories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[StoryStatus] = mapped_column(
        SAEnum(StoryStatus), default=StoryStatus.ACTIVE
    )

    # Привязка к публичной группе, где публикуется история
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"), nullable=True)

    # Канон: краткое резюме опубликованной части
    canon_summary: Mapped[Optional[str]] = mapped_column(Text)

    # Прогресс истории (количество завершённых раундов)
    rounds_completed: Mapped[int] = mapped_column(Integer, default=0)

    # Жанр истории (системное имя, например: fantasy, horror, sci_fi)
    genre: Mapped[str] = mapped_column(String(50), default="fantasy")

    group: Mapped[Optional["Group"]] = relationship(back_populates="stories")
    steps: Mapped[List["Step"]] = relationship(
        back_populates="story", cascade="all, delete-orphan"
    )
    queue_entries: Mapped[List["QueueEntry"]] = relationship(
        back_populates="story", cascade="all, delete-orphan"
    )
