"""Хендлер команды /progress.

Показывает текущий прогресс активной истории пользователя (количество раундов).
"""

from __future__ import annotations

from typing import Optional  # noqa: F401 (оставлено на будущее расширение)

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.story_service import StoryService
from src.services.utils import progress_stage_from_rounds, get_or_create_user
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu


# Локальная функция удалена: используем утилиту из services.utils


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /progress."""

    router = Router(name="progress-router")

    @router.message(Command("progress"))
    async def cmd_progress(message: Message) -> None:  # noqa: D401
        """Обработчик /progress."""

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

            from src.services.utils import find_active_story_id_for_user

            story_id = find_active_story_id_for_user(session, user.id)
            if story_id is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            service = StoryService(session)
            story = service.get_by_id(story_id)
            stage = progress_stage_from_rounds(
                story.rounds_completed, max_rounds=config.max_rounds_per_story
            )
            await message.answer(
                f"Прогресс: {stage}", reply_markup=kb_private_main_menu()
            )
        finally:
            session.close()

    return router
