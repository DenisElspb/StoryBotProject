"""Хендлер команды /help.

Выводит краткие инструкции по использованию бота.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.keyboards import kb_private_main_menu


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /help."""

    router = Router(name="help-router")

    @router.message(Command("help"))
    async def cmd_help(message: Message) -> None:  # noqa: D401
        """Обработчик /help."""

        if message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
            text = (
                "Справка (групповой чат):\n\n"
                "Доступные команды:\n"
                "- /newstory — создать историю (инициатор — админ истории)\n"
                "- /join — войти в текущую историю (до лимита)\n"
                "- /skip — пропустить текущего (для админов чата)\n"
                "- /help — эта справка\n\n"
                "Подсказка: история публикуется в группу; личные действия — в ЛС."
            )
            await message.answer(text)
            return

        # Личный чат
        text = (
            "Справка (личный чат):\n\n"
            "Доступные команды:\n"
            "- /start — регистрация\n"
            "- /mygames — моя активная история\n"
            "- /queue — очередь игроков\n"
            "- /progress — стадия прогресса\n"
            "- /canon — краткий канон\n"
            "- /story — показать текущую историю\n"
            "- /idea — отправьте идею текстом\n"
            "- /leave — выйти из истории\n"
            "- /help — эта справка\n"
        )
        await message.answer(text, reply_markup=kb_private_main_menu())

    return router
