"""Временный хендлер /chatid для отладки.

Возвращает chat_id, тип чата и user_id инициатора.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать router для команды /chatid (отладка)."""

    router = Router(name="chatid-router")

    @router.message(Command("chatid"))
    async def cmd_chatid(message: Message) -> None:  # noqa: D401
        """Ответить текущими chat_id и user_id."""

        chat = message.chat
        user = message.from_user
        lines = [
            f"chat_id: {getattr(chat, 'id', None)}",
            f"chat_type: {getattr(chat, 'type', None)}",
            f"user_id: {getattr(user, 'id', None)}",
            f"title: {getattr(chat, 'title', None)}",
        ]
        await message.answer("\n".join(lines))

    return router


