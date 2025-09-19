"""Хендлер команды /mygames (только личные чаты).

В MVP у пользователя может быть максимум одна активная история.
Команда показывает её краткое описание.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.user import User
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /mygames."""

    router = Router(name="mygames-router")

    @router.message(Command("mygames"))
    async def cmd_mygames(message: Message) -> None:  # noqa: D401
        """Обработчик /mygames: показывает активную историю пользователя."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            if tg_user is None:
                return

            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
                await message.answer("Сначала используйте /start.")
                return

            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            story = session.get(Story, entry.story_id)
            if story is None:
                await message.answer("История не найдена.")
                return

            await message.answer(
                (
                    f"Ваша активная история\n"
                    f"- Название: <b>{story.title}</b> (id={story.id})\n"
                    f"Команды: /queue, /progress, /canon, /leave"
                ),
                reply_markup=kb_private_main_menu(),
            )
        finally:
            session.close()

    return router
