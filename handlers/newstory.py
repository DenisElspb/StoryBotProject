"""Хендлер команды /newstory.

Только для группового чата. В личке отвечает: "Команда для группового чата".
В описании уточняется, что только для администратора группы
(логика прав — в будущем).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="newstory-router")

    @router.message(Command("newstory"))
    async def cmd_newstory(message: Message) -> None:  # noqa: D401
        """Обработчик /newstory (MVP-заготовка)."""

        if (
            message.chat.type != ChatType.SUPERGROUP
            and message.chat.type != ChatType.GROUP
        ):
            await message.answer("Команда для группового чата")
            return

        # MVP: пока только сообщение-заглушка. Логику создания истории добавим в п.5.2
        await message.reply(
            "Создание новой истории доступно только администратору группового чата."
        )

    return router
