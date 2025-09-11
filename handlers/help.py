"""Хендлер команды /help.

Выводит краткие инструкции по использованию бота.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /help."""

    router = Router(name="help-router")

    @router.message(Command("help"))
    async def cmd_help(message: Message) -> None:  # noqa: D401
        """Обработчик /help."""

        # Для будущей аналитики можно сохранять факт обращения к /help
        text = (
            "Справка по StoryBot:\n\n"
            "Личные чаты:\n"
            "- /idea — предложить идею для следующей сцены (MVP)\n"
            "- /queue — посмотреть очередь игроков\n"
            "- /progress — прогресс истории\n"
            "- /canon — краткое резюме опубликованной части\n\n"
            "Групповой чат:\n"
            "- /newstory — создать историю (только в группе, только админ истории)\n"
            "- /skip — админский пропуск текущего хода\n"
        )
        await message.answer(text)

    return router
