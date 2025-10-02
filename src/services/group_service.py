"""Сервис публикации сообщений в публичную группу и форматирования.

Назначение п.6.1 Плана:
- Публикация продолжений истории в read-only группу
- Управление правами доступа (валидация прав бота на публикацию)
- Единое форматирование публичных сообщений, нумерация раундов,
  подпись автора идеи, отображение текущего игрока, финальные сообщения
"""

from __future__ import annotations

from typing import Optional
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import (
    ChatMemberAdministrator,
    ChatMemberOwner,
    ChatPermissions,
    ReplyKeyboardRemove,
)
from sqlalchemy.orm import Session

from src.config import Config
from src.models.group import Group
from src.models.story import Story
from src.models.user import User
from src.services.keyboards import kb_group_system
from src.services.queue_service import QueueService
from src.services.utils import progress_stage_from_rounds, light_ttl_cache


class GroupService:
    """Публикация и форматирование сообщений для публичной группы.

    Сервис зависит от aiogram Bot, так как выполняет реальные отправки сообщений.
    Бизнес‑логика истории/очередей остаётся в соответствующих сервисах.
    """

    def __init__(self, *, session: Session, bot: Bot, config: Config) -> None:
        self._session = session
        self._bot = bot
        self._config = config
        self._queue = QueueService(session)
        self._log = logging.getLogger(__name__)

    # ----------------------------- Публичное API -----------------------------
    async def publish_public_scene(
        self, *, story_id: int, public_text: str, author_user_id: int
    ) -> None:
        """Опубликовать продолжение истории в привязанную публичную группу.

        Выполняется после фиксации шага и пересчёта прогресса.
        """

        story, group = self._get_story_and_group(story_id)
        if group is None or group.telegram_id is None:
            return

        chat_id = int(group.telegram_id)

        # Проверка прав: бот должен быть админом или владельцем,
        # чтобы гарантировать постинг
        if not await self._bot_can_post(chat_id):
            # Не бросаем исключение, чтобы не ломать UX;
            # владелец группы увидит отсутствие публикаций
            return

        round_num = max(1, int(story.rounds_completed))
        stage = progress_stage_from_rounds(
            story.rounds_completed, max_rounds=self._config.max_rounds_per_story
        )
        stage_emoji = self._stage_to_emoji(stage)
        author_display = self._user_display(author_user_id)
        next_player_display = self._next_player_display(story_id)

        text = self._format_public_scene_text(
            story_title=story.title,
            public_text=public_text,
            round_num=round_num,
            stage_emoji=stage_emoji,
            author_display=author_display,
            next_player_display=next_player_display,
            stage=stage,
        )

        # Публикация
        try:
            # Проверим размер очереди,
            # чтобы скрыть кнопку «Вступить», если лимит достигнут
            join_enabled = not self._queue.is_queue_full(
                story.id, self._config.max_queue_size
            )

            # Скрыть возможную Reply‑клавиатуру у всех участников
            try:
                await self._bot.send_message(
                    chat_id, " ", reply_markup=ReplyKeyboardRemove()
                )
            except TelegramBadRequest:
                pass

            await self._bot.send_message(
                chat_id,
                text,
                disable_web_page_preview=True,
                reply_markup=kb_group_system(
                    group_id=chat_id,
                    story_id=story.id,
                    is_admin=True,
                    join_enabled=join_enabled,
                ),
            )
        except (TelegramBadRequest, TelegramForbiddenError) as exc:
            # Логируем и игнорируем единичные ошибки отправки (нет прав/удалён)
            self._log.warning(
                "Group publish failed chat_id=%s story_id=%s: %s",
                chat_id,
                story.id,
                exc,
            )
            return

    async def publish_final_message(self, *, story_id: int) -> None:
        """Отправить финальное системное сообщение «История завершена».

        Вызывать после перевода истории в COMPLETED.
        """

        story, group = self._get_story_and_group(story_id)
        if group is None or group.telegram_id is None:
            return
        chat_id = int(group.telegram_id)

        if not await self._bot_can_post(chat_id):
            return

        text = f"📘 История завершена: <b>{story.title}</b>"
        try:
            await self._bot.send_message(chat_id, text)
        except (TelegramBadRequest, TelegramForbiddenError) as exc:
            self._log.warning(
                "Final message publish failed chat_id=%s story_id=%s: %s",
                chat_id,
                story.id,
                exc,
            )
            return

        # После завершения истории — показать панель с кнопкой «Новая история»
        try:
            await self._bot.send_message(
                chat_id,
                "Панель управления историей:",
                reply_markup=kb_group_system(
                    group_id=chat_id,
                    story_id=None,
                    is_admin=True,
                    join_enabled=True,
                ),
            )
        except (TelegramBadRequest, TelegramForbiddenError) as exc:
            self._log.warning(
                "Final panel publish failed chat_id=%s story_id=%s: %s",
                chat_id,
                story.id,
                exc,
            )
            return

    # ----------------------------- Вспомогательное ---------------------------
    def _get_story_and_group(self, story_id: int) -> tuple[Story, Optional[Group]]:
        story = self._session.get(Story, story_id)
        if story is None:
            raise LookupError(f"История id={story_id} не найдена")
        group: Optional[Group] = None
        if story.group_id is not None:
            group = self._session.get(Group, story.group_id)
        return story, group

    async def _bot_can_post(self, chat_id: int) -> bool:
        """Проверить, что бот может публиковать в чате.

        Для супергрупп/групп достаточно быть админом/владельцем
        или иметь право отправки сообщений.
        """

        try:
            me = await self._bot.get_me()
            member = await self._bot.get_chat_member(chat_id, me.id)
        except TelegramBadRequest:
            return False

        if isinstance(member, (ChatMemberAdministrator, ChatMemberOwner)):
            return True
        # Если не админ — в большинстве случаев бот всё равно может писать,
        # если не ограничен. Избегаем побочных эффектов:
        # возвращаем True и поручаем send_message обработать ошибки.
        return True

    async def ensure_read_only_group(self, *, chat_id: int) -> bool:
        """Сделать группу read-only для участников (по умолчанию).

        Требуется право администратора у бота. Если прав нет — возвращаем False,
        ошибок не бросаем, чтобы не ломать UX при создании истории.
        """

        # Проверяем, что бот админ (установка прав требует админки)
        try:
            me = await self._bot.get_me()
            member = await self._bot.get_chat_member(chat_id, me.id)
            if not isinstance(member, (ChatMemberAdministrator, ChatMemberOwner)):
                return False
        except (TelegramBadRequest, TelegramForbiddenError):
            return False

        try:
            await self._bot.set_chat_permissions(
                chat_id,
                ChatPermissions(
                    can_send_messages=False,
                    can_send_polls=False,
                    can_send_other_messages=False,
                    can_add_web_page_previews=False,
                ),
            )
            return True
        except (TelegramBadRequest, TelegramForbiddenError):
            return False

    async def disable_read_only_group(self, *, chat_id: int) -> bool:
        """Разрешить участникам писать в группу (снять read-only).

        Безопасный фоллбэк: при отсутствии прав тихо возвращает False.
        """

        # Проверяем, что бот админ (установка прав требует админки)
        try:
            me = await self._bot.get_me()
            member = await self._bot.get_chat_member(chat_id, me.id)
            if not isinstance(member, (ChatMemberAdministrator, ChatMemberOwner)):
                return False
        except (TelegramBadRequest, TelegramForbiddenError):
            return False

        try:
            await self._bot.set_chat_permissions(
                chat_id,
                ChatPermissions(
                    can_send_messages=True,
                    can_send_polls=True,
                    can_send_other_messages=True,
                    can_add_web_page_previews=True,
                ),
            )
            return True
        except (TelegramBadRequest, TelegramForbiddenError):
            return False

    def _user_display(self, user_id: int) -> str:
        user: Optional[User] = self._session.get(User, user_id)
        if user is None:
            return "игрок"
        if user.username:
            return f"@{user.username}"
        # Фоллбэк на имя
        parts = [user.first_name or "", user.last_name or ""]
        name = " ".join(p for p in parts if p).strip()
        return name or "игрок"

    def _next_player_display(self, story_id: int) -> Optional[str]:
        # Небольшой TTL-кэш, чтобы не делать одинаковые запросы подряд
        cache_key = f"next_player_display: {story_id}"
        cached = light_ttl_cache.get(cache_key)
        if isinstance(cached, str):
            return cached or None

        head = self._queue.get_current_player(story_id)
        if head is None:
            light_ttl_cache.set(cache_key, "", ttl_seconds=5.0)
            return None
        display = self._user_display(head.user_id)
        light_ttl_cache.set(cache_key, display, ttl_seconds=5.0)
        return display

    @staticmethod
    def _stage_to_emoji(stage: str) -> str:
        s = (stage or "").lower()
        if "завяз" in s:
            return "🌀"
        if "развит" in s:
            return "🔥"
        if "кульми" in s:
            return "⛰️"
        if "завер" in s or "финал" in s:
            return "🎯"
        return "🔥"

    @staticmethod
    def _format_public_scene_text(
        *,
        story_title: str,
        public_text: str,
        round_num: int,
        stage_emoji: str,
        author_display: str,
        next_player_display: Optional[str],
        stage: str,
    ) -> str:
        # Заголовок и разделители
        header = f"{stage_emoji} Раунд {round_num} • <b>{story_title}</b>\n"
        sep = "\n──────────\n"
        if round_num == 1:
            # Для первой публикации не пишем «Продолжение истории»
            body = f"{public_text.strip()}\n"
        else:
            body = f"📚 Продолжение истории: \n{public_text.strip()}\n"
        signature = f"\n🔗 Основано на идее от {author_display}"
        stage_info = f"\n\n📊 Текущая стадия истории: {stage.title()}"
        footer = (
            f"\n\n🎯 Сейчас ход: {next_player_display}" if next_player_display else ""
        )
        return header + sep + body + signature + stage_info + footer
