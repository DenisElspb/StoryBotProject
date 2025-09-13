"""Хендлер команды /skip (админ, только в группе).

Пропускает ход текущего игрока: регистрирует пропуск, вращает очередь.
Админом считается: участник с правами администратора в чате.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.group import Group
from src.models.story import Story
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.models.user import User


async def _is_chat_admin(message: Message) -> bool:
    if message.chat is None or message.from_user is None:
        return False
    member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
    status = getattr(member, "status", None)
    return status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /skip."""

    router = Router(name="skip-router")

    @router.message(Command("skip"))
    async def cmd_skip(message: Message) -> None:  # noqa: D401
        """Обработчик /skip: принудительный пропуск текущего игрока (админ)."""

        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer("Команда доступна только в группе.")
            return

        if not await _is_chat_admin(message):
            await message.answer("Недостаточно прав: требуется администратор чата.")
            return

        session = session_factory()
        try:
            # Определяем активную историю, привязанную к группе
            tg_group_id = int(message.chat.id)
            group = (
                session.query(Group).filter(Group.telegram_id == tg_group_id).first()
            )
            if group is None:
                await message.answer("Для этой группы нет активной истории.")
                return

            # Берём последнюю активную историю этой группы
            from src.models.enums import StoryStatus

            stmt = (
                select(Story)
                .where(Story.group_id == group.id)
                .where(Story.status == StoryStatus.ACTIVE)
                .order_by(Story.created_at.desc())
                .limit(1)
            )
            story = session.scalars(stmt).first()
            if story is None:
                await message.answer("Активная история не найдена.")
                return

            q = QueueService(session)
            s = StoryService(session)

            head = q.get_current_player(story.id)
            if head is None:
                await message.answer("Очередь пуста.")
                return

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
                        "Ваш ход пропущен администратором. "
                        "Вы перемещены в конец очереди.",
                    )
                except Exception:
                    pass
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
