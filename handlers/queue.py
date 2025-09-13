"""Хендлер команды /queue.

Показывает текущую очередь активной истории пользователя
(MVP: одна активная история на пользователя).
"""

from __future__ import annotations

from typing import Optional

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.queue import QueueEntry
from src.models.user import User
from src.services.queue_service import QueueService


def _find_active_story_id_for_user(session: Session, user_id: int) -> Optional[int]:
    """Определить активную историю, где пользователь состоит в очереди (MVP)."""

    entry = (
        session.query(QueueEntry)
        .filter(QueueEntry.user_id == user_id)
        .order_by(QueueEntry.created_at.desc())
        .first()
    )
    return entry.story_id if entry else None


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /queue."""

    router = Router(name="queue-router")

    @router.message(Command("queue"))
    async def cmd_queue(message: Message) -> None:  # noqa: D401
        """Обработчик /queue."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer("Команда доступна только в личном чате.")
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
                # Авто‑создание пользователя (на случай, если /start не вызывался)
                user = User(
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                    last_name=tg_user.last_name,
                )
                session.add(user)
                session.flush()
                session.commit()

            story_id = _find_active_story_id_for_user(session, user.id)
            if story_id is None:
                await message.answer("У вас сейчас нет активной истории.")
                return

            service = QueueService(session)
            entries = service.list_story_queue(story_id)
            head_entry = service.get_current_player(story_id)

            lines = ["Текущая очередь:"]
            for entry in entries:
                # 👉 всегда показывает, чей сейчас ход (голова очереди)
                is_head = head_entry is not None and entry.id == head_entry.id
                marker = "👉 " if is_head else ""
                uname = entry.user.username or f"id{entry.user.telegram_id}"
                lines.append(f"{marker}{entry.position}. @{uname}")

            await message.answer("\n".join(lines))
        finally:
            session.close()

    return router
