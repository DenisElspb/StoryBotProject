"""Хендлер команды /leave (только личные чаты).

Пользователь выходит из своей текущей активной истории (удаляется из очереди).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.queue import QueueEntry
from src.services.queue_service import QueueService
from src.services.messages import M
from src.services.keyboards import kb_private_main_menu
from src.services.utils import get_user
from src.services.private_chat_service import PrivateChatService


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /leave."""

    router = Router(name="leave-router")

    @router.message(Command("leave"))
    async def cmd_leave(message: Message) -> None:  # noqa: D401
        """Обработчик /leave: удаляет пользователя из очереди активной истории."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            tg_user = message.from_user
            if tg_user is None:
                return

            user = get_user(session, tg_user.id)
            if user is None:
                await message.answer("Сначала используйте /start.")
                return

            # Найдём любую активную запись участия (MVP: максимум одна)
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return

            service = QueueService(session)
            removed = service.remove_user_from_story_queue(
                story_id=entry.story_id, user_id=user.id
            )
            session.flush()
            session.commit()

            if removed:
                await message.answer(
                    "Вы вышли из текущей истории.",
                    reply_markup=kb_private_main_menu(),
                )
                # Уведомим нового текущего игрока в истории (если остались участники)
                try:
                    pcs = PrivateChatService(
                        session=session,
                        bot=message.bot,  # type: ignore[arg-type]
                        config=config,
                    )
                    await pcs.notify_next_player(story_id=entry.story_id)
                except Exception:
                    pass
            else:
                await message.answer(
                    "Не удалось выйти из истории. Попробуйте позже.",
                    reply_markup=kb_private_main_menu(),
                )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
