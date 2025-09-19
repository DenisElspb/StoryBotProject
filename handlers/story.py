"""Хендлер команды /story.

Показывает текущую историю:
- В группе: активная история, привязанная к этой группе
- В личке: активная история пользователя (по участию в очереди)
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.enums import StepType
from src.models.step import Step
from src.models.story import Story
from src.services.utils import find_active_story_by_user
from src.services.messages import M
from src.middlewares.chat_type import ChatTypeMiddleware
from src.services.keyboards import kb_private_main_menu


def _compose_public_story_text(
    steps: List[Step], *, max_chars: int = 3500
) -> Tuple[str, bool]:
    """Собрать публичный текст истории из шагов AI_CONTINUATION.

    Возвращает кортеж (text, truncated), где truncated=True, если текст усечён.
    """
    parts: List[str] = []
    total = 0
    truncated = False
    for step in steps:
        chunk = (step.public_text or "").strip()
        if not chunk:
            continue
        add_len = len(chunk) + (2 if parts else 0)
        if total + add_len > max_chars:
            # Обрезаем до доступного остатка
            remaining = max(0, max_chars - total - (2 if parts else 0))
            if remaining > 0:
                parts.append(("\n\n" if parts else "") + chunk[:remaining])
            truncated = True
            break
        parts.append(("\n\n" if parts else "") + chunk)
        total += add_len
    return ("".join(parts).strip(), truncated)


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="story-router")
    # Валидация типа чата: команда доступна только в личном чате
    router.message.middleware(ChatTypeMiddleware({ChatType.PRIVATE}, M.PRIVATE_ONLY))

    @router.message(Command("story"))
    async def cmd_story(message: Message) -> None:  # noqa: D401
        """Обработчик /story: доступен только в личном чате."""

        if message.chat.type != ChatType.PRIVATE:
            await message.answer(M.PRIVATE_ONLY)
            return

        session = session_factory()
        try:
            story: Optional[Story] = None

            # История по участию пользователя (утилита)
            tg_user = message.from_user
            if tg_user is None:
                return
            story = find_active_story_by_user(session, tg_user.id)

            if story is None:
                await message.answer(M.ACTIVE_STORY_NOT_FOUND)
                return

            # Выборка публичных сцен
            steps_stmt = (
                select(Step)
                .where(Step.story_id == story.id)
                .where(Step.step_type == StepType.AI_CONTINUATION)
                .order_by(Step.order_index.asc(), Step.id.asc())
            )
            steps = list(session.scalars(steps_stmt).all())
            if not steps:
                await message.answer(M.story_no_public_scenes(story.title))
                return

            text, truncated = _compose_public_story_text(steps)
            suffix = M.TRUNCATED_SUFFIX if truncated else ""
            header = M.story_header(story.title)
            await message.answer(
                header + text + suffix, reply_markup=kb_private_main_menu()
            )
        finally:
            session.close()

    return router
