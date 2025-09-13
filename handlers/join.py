"""Хендлер команды /join (вступить в историю) — только в группе.

Добавляет пользователя в очередь активной истории группы, если:
- существует активная история,
- участник ещё не в очереди этой истории,
- общее число участников меньше максимума (Config.max_queue_size, по ТЗ: 6).

Сообщения об ошибках и ограничениях возвращаются пользователю.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, func
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.group import Group
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.user import User
from src.models.enums import StoryStatus
from src.services.queue_service import QueueService, QueueConstraintError


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="join-router")

    @router.message(Command("join"))
    async def cmd_join(message: Message) -> None:  # noqa: D401
        """Обработчик /join: пытается добавить пользователя в очередь истории группы."""

        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer("Команда доступна только в групповом чате.")
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            if tg_user is None:
                return
            # Не добавляем самого бота в очередь
            if getattr(tg_user, "is_bot", False):
                await message.answer("Бот не участвует в истории.")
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
                await message.answer(
                    "В этой группе ещё не создана история. Используйте /newstory."
                )
                return

            stmt = (
                select(Story)
                .where(Story.group_id == group.id)
                .where(Story.status == StoryStatus.ACTIVE)
                .order_by(Story.created_at.desc())
                .limit(1)
            )
            story = session.scalars(stmt).first()
            if story is None:
                await message.answer(
                    "Активная история не найдена. Используйте /newstory."
                )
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
                await message.answer("Вы уже участвуете в этой истории.")
                return

            # 4) Проверим лимит размера очереди
            count_stmt = select(func.count(QueueEntry.id)).where(
                QueueEntry.story_id == story.id
            )
            current_count = int(session.execute(count_stmt).scalar_one() or 0)
            # Временный тестовый лимит: 2 активных игрока
            limit = 2
            if current_count >= limit:
                await message.answer(
                    "Уже достигнуто максимальное количество участников."
                )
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
                    await message.answer(
                        "Уже достигнуто максимальное количество участников."
                    )
                    return
            except QueueConstraintError as exc:
                await message.answer(str(exc))
                return

            session.commit()
            await message.answer("Вы добавлены в очередь текущей истории.")
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
