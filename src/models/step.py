"""Модель шага истории (публичный текст и приватная идея)."""

from __future__ import annotations

from typing import Optional, TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin
from src.models.enums import StepType

if TYPE_CHECKING:
    from .story import Story
    from .user import User


class Step(TimestampMixin, Base):
    __tablename__ = "steps"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id"), index=True)
    order_index: Mapped[int] = mapped_column(Integer, index=True)

    # Тип шага: приватная идея пользователя или публичное продолжение ИИ
    step_type: Mapped[StepType] = mapped_column(SAEnum(StepType))

    # Приватная идея пользователя (не публикуется)
    user_idea_private: Mapped[Optional[str]] = mapped_column(Text)

    # Публичный текст продолжения от ИИ
    public_text: Mapped[Optional[str]] = mapped_column(Text)

    # Автор приватной идеи, если применимо
    author_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    story: Mapped["Story"] = relationship(back_populates="steps")
    author_user: Mapped[Optional["User"]] = relationship(back_populates="steps")
