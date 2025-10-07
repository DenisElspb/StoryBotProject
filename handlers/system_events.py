"""Системные события чатов (добавление/изменение статуса бота).

Показываем панель управления в группе автоматически, когда бота добавляют
или повышают до администратора. Кнопка «Новая история» видна, когда
нет активной истории, нажатие дополнительно проверяется в callbacks.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.types import ChatMemberUpdated, ReplyKeyboardRemove
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.services.keyboards import kb_group_system
from src.services.utils import find_active_story_by_group


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="system-events-router")

    @router.my_chat_member()
    async def on_my_chat_member(event: ChatMemberUpdated) -> None:
        """Автопоказ панели в группе, когда бота добавляют/меняют статус.

        Показываем панель всегда для групп/супергрупп.
        «Новая история» появится, если активной истории нет.
        """

        if event.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            return

        chat_id = int(event.chat.id)

        # Показываем панель только при повышении бота до администратора/создателя,
        # чтобы избежать дублей при обычном добавлении в группу.
        old_status = getattr(event.old_chat_member, "status", None)
        new_status = getattr(event.new_chat_member, "status", None)
        admin_statuses = {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}
        if not (new_status in admin_statuses and old_status not in admin_statuses):
            return

        session = session_factory()
        try:
            story = find_active_story_by_group(session, chat_id)
        finally:
            session.close()

        # На всякий случай скрываем Reply‑клавиатуру
        try:
            await event.bot.send_message(  # type: ignore[union-attr]
                chat_id, " ", reply_markup=ReplyKeyboardRemove()
            )
        except Exception:
            pass

        # Рисуем панель. is_admin=True — показываем «Новая история» всем,
        # доступ всё равно проверяется в callback по правам отправителя.
        await event.bot.send_message(  # type: ignore[union-attr]
            chat_id,
            "Панель управления историей:",
            reply_markup=kb_group_system(
                group_id=chat_id,
                story_id=(story.id if story else None),
                is_admin=True,
                join_enabled=True,
            ),
        )

    return router
