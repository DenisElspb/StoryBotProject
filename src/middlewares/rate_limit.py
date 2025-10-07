"""Глобальный rate limiting middleware (aiogram 3).

Ограничивает частоту сообщений по пользователю и, опционально, по командам.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict, Optional

from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject


class RateLimitMiddleware(BaseMiddleware):
    """Простой limiter: минимальный интервал между сообщениями от одного пользователя.

    Можно задать отдельные интервалы для конкретных команд.
    """

    def __init__(
        self,
        *,
        default_min_interval_sec: float = 0.8,
        command_min_intervals: Optional[Dict[str, float]] = None,
        too_many_message_factory: Optional[Callable[[float], str]] = None,
    ) -> None:
        self.default_min_interval_sec = max(0.0, float(default_min_interval_sec))
        self.command_min_intervals = command_min_intervals or {}
        self._last_seen_by_user: Dict[int, float] = {}
        self.too_many_message_factory: Optional[
            Callable[[float], str]
        ] = too_many_message_factory

    def _extract_command(self, message: Message) -> Optional[str]:
        text = getattr(message, "text", None) or ""
        if not text.startswith("/"):
            return None
        # Берём первую «/cmd» без параметров
        cmd = text.split()[0].split("@")[0]
        return cmd[1:] if cmd.startswith("/") else None

    def _get_required_interval(self, message: Message) -> float:
        cmd = self._extract_command(message)
        if cmd and cmd in self.command_min_intervals:
            return max(0.0, float(self.command_min_intervals[cmd]))
        return self.default_min_interval_sec

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        # Унифицированно поддерживаем Message и CallbackQuery
        user = getattr(event, "from_user", None)
        if user is None and isinstance(event, CallbackQuery):
            user = getattr(event, "from_user", None)
        user_id = getattr(user, "id", None)
        if user_id is None:
            return await handler(event, data)

        # Для колбэков используем командный интервал по данным исходного сообщения,
        # либо общий дефолт
        base_message = event.message if isinstance(event, CallbackQuery) else event
        required_interval = self._get_required_interval(
            base_message  # type: ignore[arg-type]
        )
        if required_interval <= 0:
            return await handler(event, data)

        now = time.monotonic()
        last = self._last_seen_by_user.get(user_id, 0.0)
        delta = now - last

        if delta < required_interval:
            # Слишком часто
            if self.too_many_message_factory is not None:
                remaining = max(0.0, required_interval - delta)
                try:
                    await event.answer(self.too_many_message_factory(remaining))  # type: ignore[attr-defined]
                except Exception:
                    pass
            return

        self._last_seen_by_user[user_id] = now
        return await handler(event, data)
