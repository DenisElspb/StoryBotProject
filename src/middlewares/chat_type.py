"""Middleware проверки типа чата (aiogram 3).

Использование:
- Подключать к отдельным роутерам для форсирования типа чата и единых сообщений UX.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict, Iterable, Set

from aiogram.enums import ChatType
from aiogram.types import Message, TelegramObject  # noqa: F401
from aiogram.dispatcher.middlewares.base import BaseMiddleware


class ChatTypeMiddleware(BaseMiddleware):
    """Проверяет, что событие из допустимого типа чата.

    При несоответствии отвечает сообщением и не передаёт управление дальше.
    """

    def __init__(self, allowed_chat_types: Iterable[ChatType], fail_text: str) -> None:
        self.allowed_chat_types: Set[ChatType] = set(allowed_chat_types)
        self.fail_text = fail_text

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        chat = getattr(event, "chat", None)
        chat_type = getattr(chat, "type", None)
        if chat_type not in self.allowed_chat_types:
            try:
                await event.answer(self.fail_text)  # type: ignore[attr-defined]
            except Exception:
                # Игнорируем ошибки отправки ответа
                pass
            return  # прерываем обработку цепочки
        return await handler(event, data)
