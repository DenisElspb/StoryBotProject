"""Хендлер команды /canon.

Показывает текущий канон (резюме) активной истории пользователя.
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
from src.services.story_service import StoryService
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu


def _find_active_story_id_for_user(session: Session, user_id: int) -> Optional[int]:
    entry = (
        session.query(QueueEntry)
        .filter(QueueEntry.user_id == user_id)
        .order_by(QueueEntry.created_at.desc())
        .first()
    )
    return entry.story_id if entry else None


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
            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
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
