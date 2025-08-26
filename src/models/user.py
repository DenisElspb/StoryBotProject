"""Модель пользователя."""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin

if TYPE_CHECKING:  # импорт только для типизации, не влияет на рантайм
    from .step import Step
    from .queue import QueueEntry


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128))
    last_name: Mapped[Optional[str]] = mapped_column(String(128))

    # backrefs
    steps: Mapped[List["Step"]] = relationship(back_populates="author_user")
    queue_entries: Mapped[List["QueueEntry"]] = relationship(back_populates="user")
