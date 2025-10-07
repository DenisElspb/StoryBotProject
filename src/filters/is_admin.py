"""Фильтр: проверка, что пользователь является администратором чата.

Используется для команд, доступных только администраторам (например, /skip).
"""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message
from aiogram.enums import ChatMemberStatus


class IsChatAdmin(BaseFilter):
    """Возвращает True, если отправитель сообщения — администратор чата."""

    async def __call__(self, message: Message) -> bool:  # type: ignore[override]
        if message.chat is None or message.from_user is None:
            return False
        try:
            member = await message.bot.get_chat_member(  # type: ignore[union-attr]
                message.chat.id, message.from_user.id
            )
            status = getattr(member, "status", None)
            return status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}
        except Exception:
            return False
