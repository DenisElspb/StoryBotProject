"""Хендлер команды /idea (только личные чаты).

Если у пользователя нет активной истории (нет записи в queue_entries),
выводим: "У вас сейчас нет активной истории.".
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


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="idea-router")
    logger = logging.getLogger(__name__)

    @router.message(Command("idea"))
    async def cmd_idea(message: Message) -> None:  # noqa: D401
        """Обработчик /idea: проверяет участие пользователя в активной истории."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            logger.debug("/idea: user=%s", getattr(message.from_user, "id", None))
            tg_user = message.from_user
            if tg_user is None:
                return

            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
                await message.answer(M.START_FIRST)
                return

            story = find_active_story_by_user(session, tg_user.id)
            if story is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            # Проверим, его ли сейчас ход (голова очереди)
            q = QueueService(session)
            head = q.get_current_player(story.id)
            if head is None:
                await message.answer(M.QUEUE_EMPTY)
                return
            if head.user_id != user.id:
                await message.answer(M.NOT_YOUR_TURN)
                return

            await message.answer(
                M.SEND_IDEA_PROMPT, reply_markup=kb_private_main_menu()
            )
        finally:
            session.close()

    return router
