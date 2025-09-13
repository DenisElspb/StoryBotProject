"""Хендлер команды /idea (только личные чаты).

Если у пользователя нет активной истории (нет записи в queue_entries),
выводим: "У вас сейчас нет активной истории.".
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.user import User
from src.services.queue_service import QueueService


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="idea-router")

    @router.message(Command("idea"))
    async def cmd_idea(message: Message) -> None:  # noqa: D401
        """Обработчик /idea: проверяет участие пользователя в активной истории."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer("Команда доступна только в личном чате.")
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            if tg_user is None:
                return

            user = session.query(User).filter(User.telegram_id == tg_user.id).first()
            if user is None:
                await message.answer("Сначала используйте /start.")
                return

            q_stmt = select(QueueEntry).where(QueueEntry.user_id == user.id).limit(1)
            q_entry = session.scalars(q_stmt).first()
            if q_entry is None:
                await message.answer("У вас сейчас нет активной истории.")
                return

            story = session.get(Story, q_entry.story_id)
            if story is None:
                await message.answer("У вас сейчас нет активной истории.")
                return

            # Проверим, его ли сейчас ход (голова очереди)
            q = QueueService(session)
            head = q.get_current_player(story.id)
            if head is None:
                await message.answer(
                    "Очередь пуста. Создайте историю и добавьте игроков."
                )
                return
            if head.user_id != user.id:
                await message.answer(
                    "Сейчас не ваш ход. Дождитесь очереди или проверьте /queue."
                )
                return

            await message.answer("Пришлите вашу идею текстом следующим сообщением.")
        finally:
            session.close()

    return router
