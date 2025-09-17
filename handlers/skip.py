"""Хендлер команды /skip (админ, только в группе).

Пропускает ход текущего игрока: регистрирует пропуск, вращает очередь.
Админом считается: участник с правами администратора в чате.
"""

from __future__ import annotations

import logging
from aiogram import Router
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.models.user import User
from src.services.utils import (
    find_active_story_with_queue_by_group,
    find_active_story_by_user,
)
from src.services.messages import M
from src.middlewares.chat_type import ChatTypeMiddleware
from src.filters.is_admin import IsChatAdmin


async def _is_chat_admin(message: Message) -> bool:
    if message.chat is None or message.from_user is None:
        return False
    member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
    status = getattr(member, "status", None)
    return status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /skip."""

    router = Router(name="skip-router")
    logger = logging.getLogger(__name__)

    # Валидация типа чата: только группа/супергруппа
    router.message.middleware(
        ChatTypeMiddleware({ChatType.GROUP, ChatType.SUPERGROUP}, M.GROUP_ONLY)
    )

    @router.message(Command("skip"), IsChatAdmin())
    async def cmd_skip(message: Message) -> None:  # noqa: D401
        """Обработчик /skip: принудительный пропуск текущего игрока (админ)."""

        # Дополнительные проверки останутся как fallback, но обычно не сработают
        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer(M.GROUP_ONLY)
            return

        session = session_factory()
        try:
            logger.debug(
                "/skip: chat=%s user=%s",
                getattr(message.chat, "id", None),
                getattr(message.from_user, "id", None),
            )
            # Определяем активную историю, привязанную к группе
            tg_group_id = int(message.chat.id)
            story = find_active_story_with_queue_by_group(session, tg_group_id)
            if story is None:
                await message.answer(M.ACTIVE_STORY_NOT_FOUND)
                return

            q = QueueService(session)
            s = StoryService(session)

            # Проверяем размер очереди:
            # если один участник — пропуск не имеет смысла
            entries = q.list_story_queue(story.id)
            if not entries:
                await message.answer(M.ACTIVE_STORY_NOT_FOUND)
                return
            if len(entries) == 1:
                lone = entries[0]
                lone_user = session.get(User, lone.user_id)

                # 1) Если единственный участник уже не состоит
                #    в активной истории (по util) — удаляем историю как застывшую
                lone_has_active = False
                if lone_user and lone_user.telegram_id:
                    lone_has_active = (
                        find_active_story_by_user(session, lone_user.telegram_id)
                        is not None
                    )
                if not lone_has_active:
                    from src.models.story import Story

                    stale_story = session.get(Story, story.id)
                    if stale_story is not None:
                        session.delete(stale_story)
                        session.commit()
                    await message.answer(M.ACTIVE_STORY_NOT_FOUND)
                    return

                # 2) Проверим членство единственного участника в группе
                #    (если left/kicked) — уберём его из очереди и при пустой
                #    очереди удалим историю
                try:
                    member = await message.bot.get_chat_member(
                        message.chat.id,
                        lone_user.telegram_id if lone_user else 0,
                    )
                    status = getattr(member, "status", None)
                    if status in {ChatMemberStatus.LEFT, ChatMemberStatus.KICKED}:
                        q.remove_user_from_story_queue(
                            story_id=story.id, user_id=lone.user_id
                        )
                        session.flush()
                        # после удаления смотрим, остались ли кто‑то
                        if not q.list_story_queue(story.id):
                            from src.models.story import Story

                            stale_story = session.get(Story, story.id)
                            if stale_story is not None:
                                session.delete(stale_story)
                            session.commit()
                            await message.answer(M.ACTIVE_STORY_NOT_FOUND)
                            return
                except Exception:
                    # игнорируем ошибки запроса членства,
                    # переходим к сообщению о запрете пропуска
                    pass

                await message.answer(M.SKIP_NOT_ALLOWED_SINGLE)
                return
            head = entries[0]

            # Регистрируем пропуск и вращаем
            q.register_skip(story_id=story.id, user_id=head.user_id)
            q.move_first_to_end(story.id)
            s.recalc_progress(story.id)  # прогресс не изменится, но корректно вызывать
            session.flush()
            session.commit()

            await message.answer("Текущий игрок пропущен. Очередь обновлена.")
            # Уведомим пропущенного игрока в личке (если возможна отправка)
            skipped_user = session.get(User, head.user_id)
            if skipped_user and skipped_user.telegram_id:
                try:
                    await message.bot.send_message(
                        skipped_user.telegram_id,
                        (
                            "Ваш ход пропущен администратором. "
                            "Вы перемещены в конец очереди."
                        ),
                    )
                except Exception:
                    pass
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # Второй хендлер на тот же /skip без прав — вернёт явное сообщение об ограничении
    @router.message(Command("skip"))
    async def cmd_skip_denied(message: Message) -> None:
        await message.answer(M.ADMIN_REQUIRED)

    return router
