"""Сервис уведомлений в личные чаты (п.6.2 Плана).

Назначение:
- Единая точка отправки личных сообщений пользователям (DM) через aiogram Bot
- Уведомления очереди: вступление, пропуск, чей сейчас ход

Требования:
- Безопасная отправка (тихо игнорируем недоступные лички/ошибки Telegram)
- Соответствие PEP8 и типизации
"""

from __future__ import annotations

from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy.orm import Session

from src.config import Config
from src.models.story import Story
from src.models.user import User
from src.services.messages import M
from src.services.queue_service import QueueService


class PrivateChatService:
    """Отправка личных уведомлений пользователям.

    Инкапсулирует логику поиска Telegram ID, форматирования сообщений
    и безопасной отправки. Бизнес-логика очереди остаётся в сервисах.
    """

    def __init__(self, *, session: Session, bot: Bot, config: Config) -> None:
        self._session = session
        self._bot = bot
        self._config = config
        self._queue = QueueService(session)

    # ----------------------------- Публичное API -----------------------------
    async def notify_user(self, user_id: int, text: str) -> bool:
        """Отправить произвольное уведомление пользователю в личку.

        Returns:
            bool: True, если сообщение доставлено; False при ошибке/недоступности.
        """

        return await self._send_dm_by_user_id(user_id, text)

    async def notify_joined(self, *, user_id: int, story_id: int) -> bool:
        """Сообщить пользователю, что он вступил в историю.

        Returns:
            bool: True при успешной доставке, иначе False.
        """

        story = self._session.get(Story, story_id)
        if story is None:
            return False
        return await self._send_dm_by_user_id(user_id, M.joined_queue(story.title))

    async def notify_skipped(self, *, user_id: int, story_id: int) -> bool:
        """Сообщить пользователю о пропуске хода (таймаут/админ).

        Returns:
            bool: True при успешной доставке, иначе False.
        """

        story = self._session.get(Story, story_id)
        if story is None:
            return False
        return await self._send_dm_by_user_id(user_id, M.turn_skipped(story.title))

    async def notify_next_player(self, *, story_id: int) -> bool:
        """Уведомить текущего игрока очереди, что сейчас его ход.

        Returns:
            bool: True при успешной доставке, иначе False.
        """

        head = self._queue.get_current_player(story_id)
        if head is None:
            return False
        story = self._session.get(Story, story_id)
        if story is None:
            return False
        return await self._send_dm_by_user_id(head.user_id, M.turn_now(story.title))

    # --------------------------- Вспомогательное ----------------------------
    async def _send_dm_by_user_id(self, user_id: int, text: str) -> bool:
        user: Optional[User] = self._session.get(User, user_id)
        if user is None or not user.telegram_id:
            return False
        try:
            await self._bot.send_message(int(user.telegram_id), text)
            return True
        except (TelegramBadRequest, TelegramForbiddenError):
            # Пользователь мог не начать диалог с ботом/запретить сообщения — игнорируем
            return False
