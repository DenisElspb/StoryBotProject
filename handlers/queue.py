"""Хендлер команды /queue.

Показывает текущую очередь активной истории пользователя
(MVP: одна активная история на пользователя).
"""

from __future__ import annotations

import logging

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.user import User
from src.services.queue_service import QueueService
from src.services.utils import find_active_story_by_user
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu


logger = logging.getLogger(__name__)


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /queue."""

    router = Router(name="queue-router")

    @router.message(Command("queue"))
    async def cmd_queue(message: Message) -> None:  # noqa: D401
        """Обработчик /queue."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            logger.debug("/queue: user=%s", getattr(message.from_user, "id", None))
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

            story = find_active_story_by_user(session, tg_user.id)
            if story is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            service = QueueService(session)
            entries = service.list_story_queue(story.id)
            head_entry = service.get_current_player(story.id)

            lines = ["Текущая очередь:"]
            for entry in entries:
                # 👉 всегда показывает, чей сейчас ход (голова очереди)
                is_head = head_entry is not None and entry.id == head_entry.id
                marker = "👉 " if is_head else ""
                uname = entry.user.username or f"id{entry.user.telegram_id}"
                lines.append(f"{marker}{entry.position}. @{uname}")

            await message.answer("\n".join(lines), reply_markup=kb_private_main_menu())
        finally:
            session.close()

    return router
