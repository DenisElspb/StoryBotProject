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
from src.models.enums import StepType, StoryStatus
from src.models.group import Group
from src.models.queue import QueueEntry
from src.models.step import Step
from src.models.story import Story
from src.models.user import User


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

    @router.message(Command("story"))
    async def cmd_story(message: Message) -> None:  # noqa: D401
        """Обработчик /story: выводит публичный текст текущей истории."""

        session = session_factory()
        try:
            story: Optional[Story] = None

            if message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
                # История по текущей группе
                tg_group_id = int(message.chat.id)
                group = (
                    session.query(Group)
                    .filter(Group.telegram_id == tg_group_id)
                    .first()
                )
                if group is None:
                    await message.answer("Для этой группы ещё нет историй.")
                    return
                stmt = (
                    select(Story)
                    .where(Story.group_id == group.id)
                    .where(Story.status == StoryStatus.ACTIVE)
                    .order_by(Story.created_at.desc())
                    .limit(1)
                )
                story = session.scalars(stmt).first()
            else:
                # История по участию пользователя
                tg_user = message.from_user
                if tg_user is None:
                    return
                user = (
                    session.query(User).filter(User.telegram_id == tg_user.id).first()
                )
                if user is None:
                    await message.answer("Сначала используйте /start.")
                    return
                q_stmt = (
                    select(QueueEntry).where(QueueEntry.user_id == user.id).limit(1)
                )
                q_entry = session.scalars(q_stmt).first()
                if q_entry is None:
                    await message.answer("У вас нет активной истории.")
                    return
                story = session.get(Story, q_entry.story_id)

            if story is None:
                await message.answer("Активная история не найдена.")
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
                await message.answer(
                    f"История <b>{story.title}</b> пока не имеет опубликованных сцен."
                )
                return

            text, truncated = _compose_public_story_text(steps)
            suffix = "\n\n… (усечено)" if truncated else ""
            header = f"<b>📖 {story.title}</b>\n"
            await message.answer(header + text + suffix)
        finally:
            session.close()

    return router
