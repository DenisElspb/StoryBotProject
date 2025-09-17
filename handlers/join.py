"""Хендлер команды /join (вступить в историю) — только в группе.

Добавляет пользователя в очередь активной истории группы, если:
- существует активная история,
- участник ещё не в очереди этой истории,
- общее число участников меньше максимума (Config.max_queue_size, по ТЗ: 6).

Сообщения об ошибках и ограничениях возвращаются пользователю.
"""

from __future__ import annotations

import logging
from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, func
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.group import Group
from src.models.queue import QueueEntry
from src.models.user import User
from src.services.queue_service import QueueService, QueueConstraintError
from src.services.utils import find_active_story_by_group
from src.services.messages import M


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="join-router")
    logger = logging.getLogger(__name__)

    @router.message(Command("join"))
    async def cmd_join(message: Message) -> None:  # noqa: D401
        """Обработчик /join: пытается добавить пользователя в очередь истории группы."""

        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer(M.GROUP_CHAT_ONLY)
            return

        session = session_factory()
        try:
            logger.debug(
                "/join: chat=%s user=%s",
                getattr(message.chat, "id", None),
                getattr(message.from_user, "id", None),
            )
            tg_user = message.from_user
            if tg_user is None:
                return
            # Не добавляем самого бота в очередь
            if getattr(tg_user, "is_bot", False):
                await message.answer(M.BOT_CANNOT_JOIN)
                return

            # 1) Найдём/создадим пользователя
            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
                user = User(
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                    last_name=tg_user.last_name,
                )
                session.add(user)
                session.flush()

            # 2) Определим активную историю группы
            tg_group_id = int(message.chat.id)
            group = (
                session.query(Group).filter(Group.telegram_id == tg_group_id).first()
            )
            if group is None:
                await message.answer(M.GROUP_NO_STORY_USE_NEW)
                return

            story = find_active_story_by_group(session, tg_group_id)
            if story is None:
                await message.answer(M.ACTIVE_STORY_NOT_FOUND_USE_NEW)
                return

            # 3) Проверим, не в очереди ли уже пользователь этой истории
            exists_stmt = (
                select(QueueEntry.id)
                .where(
                    (QueueEntry.story_id == story.id) & (QueueEntry.user_id == user.id)
                )
                .limit(1)
            )
            exists = session.execute(exists_stmt).scalar_one_or_none() is not None
            if exists:
                await message.answer(M.ALREADY_IN_STORY)
                return

            # 4) Проверим лимит размера очереди (из конфига)
            count_stmt = select(func.count(QueueEntry.id)).where(
                QueueEntry.story_id == story.id
            )
            current_count = int(session.execute(count_stmt).scalar_one() or 0)
            limit = config.max_queue_size
            if current_count >= limit:
                await message.answer(M.QUEUE_LIMIT_REACHED)
                return

            # 5) Добавим пользователя
            q = QueueService(session)
            try:
                q.add_user_to_story_queue(story_id=story.id, user_id=user.id)
                session.flush()
                # Повторная проверка лимита на случай гонки
                post_count = int(session.execute(count_stmt).scalar_one() or 0)
                if post_count > limit:
                    # Откатываем добавление и сообщаем о лимите
                    q.remove_user_from_story_queue(story_id=story.id, user_id=user.id)
                    session.flush()
                    session.commit()
                    await message.answer(M.QUEUE_LIMIT_REACHED)
                    return
            except QueueConstraintError as exc:
                await message.answer(str(exc))
                return

            session.commit()
            await message.answer(M.ADDED_TO_QUEUE)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
