from __future__ import annotations

from typing import Optional, cast
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.group import Group
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.enums import StoryStatus
from src.models.user import User


def find_active_story_by_group(session: Session, tg_group_id: int) -> Optional[Story]:
    group = session.query(Group).filter(Group.telegram_id == tg_group_id).first()
    if group is None:
        return None
    stmt = (
        select(Story)
        .where(Story.group_id == group.id)
        .where(Story.status == StoryStatus.ACTIVE)
        .order_by(Story.created_at.desc())
        .limit(1)
    )
    return cast(Optional[Story], session.scalars(stmt).first())


def find_active_story_with_queue_by_group(
    session: Session, tg_group_id: int
) -> Optional[Story]:
    """Найти активную историю группы, у которой есть участники очереди.

    Если таких нет, вернуть последнюю активную историю (как fallback).
    """
    group = session.query(Group).filter(Group.telegram_id == tg_group_id).first()
    if group is None:
        return None
    # Сначала пробуем истории с непустой очередью
    stmt_with_queue = (
        select(Story)
        .join(QueueEntry, QueueEntry.story_id == Story.id)
        .where(Story.group_id == group.id)
        .where(Story.status == StoryStatus.ACTIVE)
        .order_by(Story.created_at.desc())
        .limit(1)
    )
    story = session.scalars(stmt_with_queue).first()
    if story is not None:
        return cast(Optional[Story], story)
    # Если нет активной истории с участниками — возвращаем None
    return None


def find_active_story_by_user(session: Session, tg_user_id: int) -> Optional[Story]:
    """Найти активную историю, в которой участвует пользователь.

    Важно: учитываем только истории со статусом ACTIVE, чтобы завершённые
    истории не считались актуальными для ввода идей.
    """
    user: Optional[User] = (
        session.query(User).filter(User.telegram_id == tg_user_id).first()
    )
    if user is None:
        return None

    stmt = (
        select(Story)
        .join(QueueEntry, QueueEntry.story_id == Story.id)
        .where(QueueEntry.user_id == user.id)
        .where(Story.status == StoryStatus.ACTIVE)
        .order_by(Story.created_at.desc())
        .limit(1)
    )
    return cast(Optional[Story], session.scalars(stmt).first())


def progress_stage_from_rounds(rounds_completed: int, *, max_rounds: int = 10) -> str:
    if rounds_completed <= 0:
        return "завязка"
    if 1 <= rounds_completed <= 3:
        return "развитие"
    if 4 <= rounds_completed <= 5:
        return "кульминация"
    if rounds_completed >= max_rounds:
        return "завершение"
    return "развитие"
