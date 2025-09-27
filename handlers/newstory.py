"""Хендлер команды /newstory.

Только для группового чата. В личке отвечает: "Команда для группового чата".
В описании уточняется, что только для администратора группы
(логика прав — в будущем).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.group import Group
from src.services.utils import find_active_story_by_group, find_active_story_by_user
from src.services.messages import M
from src.services.keyboards import kb_group_genres
from src.services.genre_service import GenreManager


def _extract_title_from_text(full_text: str | None) -> str | None:
    """Извлечь заголовок из текста команды `/newstory <title>`.

    Возвращает None, если заголовка нет.
    """
    if not full_text:
        return None
    parts = full_text.strip().split(maxsplit=1)
    if len(parts) < 2:
        return None
    title = parts[1].strip()
    return title or None


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="newstory-router")

    @router.message(Command("newstory"))
    async def cmd_newstory(message: Message) -> None:  # noqa: D401
        """Обработчик /newstory: сначала выбор жанра, затем создание истории.

        Ограничения MVP:
        - Команда доступна только в групповых чатах
        - Инициатор считается админом истории на уровне хендлеров (без БД)
        - Заголовок можно передать как аргумент: `/newstory Заголовок`
        """

        if (
            message.chat.type != ChatType.SUPERGROUP
            and message.chat.type != ChatType.GROUP
        ):
            await message.answer(M.GROUP_CHAT_ONLY)
            return

        session = session_factory()
        try:
            # 1) Зафиксировать/создать запись группы
            tg_group_id = int(message.chat.id)
            tg_group_title = (message.chat.title or "Группа").strip()
            group = (
                session.query(Group).filter(Group.telegram_id == tg_group_id).first()
            )
            if group is None:
                group = Group(telegram_id=tg_group_id, title=tg_group_title)
                session.add(group)
                session.flush()

            # 2) Проверка: в группе уже есть активная история?
            existing = find_active_story_by_group(session, tg_group_id)
            if existing is not None:
                await message.answer(M.GROUP_ALREADY_HAS_ACTIVE)
                return

            # 3) Проверка MVP: пользователь уже участвует в активной истории?
            tg_user = message.from_user
            if tg_user is not None:
                user_active_story = find_active_story_by_user(session, tg_user.id)
                if user_active_story is not None:
                    await message.answer(
                        (
                            "❌ В MVP вы можете участвовать только в одной истории одновременно.\n"
                            "Сначала завершите текущую историю или выйдите из неё."
                        )
                    )
                    return
            # 3) Показать выбор жанров (без создания истории на этом шаге)
            gm = GenreManager()
            genres = gm.list()
            await message.answer(
                "Выберите жанр новой истории:",
                reply_markup=kb_group_genres(group_id=tg_group_id, genres=genres),
            )
            return
        finally:
            session.close()

    return router
