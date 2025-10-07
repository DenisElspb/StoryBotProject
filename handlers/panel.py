"""Хендлер команды /help (только в группе):

Публикует системное сообщение с инлайн‑кнопками:
- «Вступить в историю» (если есть активная история)
- «Новая история» (если отправитель — админ чата)
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.filters import Command
from aiogram.types import Message, ReplyKeyboardRemove
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.keyboards import kb_group_system
from src.services.messages import M
from src.services.utils import find_active_story_by_group


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="panel-router")

    @router.message(Command("help"))
    async def cmd_help_group(message: Message) -> None:  # noqa: D401
        """Опубликовать панель с кнопками под текущую активную историю."""

        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer(M.GROUP_CHAT_ONLY)
            return

        # Проверим активную историю группы
        session = session_factory()
        try:
            tg_group_id = int(message.chat.id)
            story = find_active_story_by_group(session, tg_group_id)
        finally:
            session.close()

        # Разрешим команду всем, но «Новая история» показываем только админам чата
        is_admin = False
        try:
            member = await message.bot.get_chat_member(  # type: ignore[arg-type,union-attr]
                message.chat.id, message.from_user.id  # type: ignore[union-attr]
            )
            status = getattr(member, "status", None)
            is_admin = status in {
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.CREATOR,
            }
        except Exception:
            is_admin = False

        # На всякий случай скрываем Reply‑клавиатуру, если она была показана ранее
        try:
            await message.answer(" ", reply_markup=ReplyKeyboardRemove())
        except Exception:
            pass

        await message.answer(
            "Панель управления историей:",
            reply_markup=kb_group_system(
                group_id=int(message.chat.id),
                story_id=(story.id if story else None),
                is_admin=is_admin,
                join_enabled=True,
            ),
        )

    return router
