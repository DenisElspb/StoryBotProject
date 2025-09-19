"""Хендлер команды /menu (личный чат): показывает инлайн‑меню.

Соответствует требованиям п. 5.5: отображение меню через InlineKeyboard по команде.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message

from src.services.keyboards import kb_private_main_menu_inline


def get_router() -> Router:
    """Создать и вернуть router для команды /menu."""

    router = Router(name="menu-router")

    @router.message(Command("menu"))
    async def cmd_menu(message: Message) -> None:  # noqa: D401
        """Обработчик /menu: показывает инлайн‑кнопки в личке."""
        if message.chat.type not in (ChatType.PRIVATE,):
            await message.answer("Команда доступна только в личном чате.")
            return
        await message.answer(
            "Главное меню:", reply_markup=kb_private_main_menu_inline()
        )

    return router
