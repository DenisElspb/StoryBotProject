"""Хендлер команды /canon.

Показывает текущий канон (резюме) активной истории пользователя.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.story_service import StoryService
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu
from src.services.utils import get_or_create_user, find_active_story_id_for_user


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /canon."""

    router = Router(name="canon-router")

    @router.message(Command("canon"))
    async def cmd_canon(message: Message) -> None:  # noqa: D401
        """Обработчик /canon."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            if tg_user is None:
                return
            user = get_or_create_user(session, tg_user)
            session.flush()
            session.commit()

            story_id = find_active_story_id_for_user(session, user.id)
            if story_id is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            service = StoryService(session)
            canon = service.get_canon_text(story_id)
            if not canon:
                await message.answer("Канон пока пуст. Сыграйте первый раунд.")
                return

            await message.answer(canon, reply_markup=kb_private_main_menu())
        finally:
            session.close()

    return router
