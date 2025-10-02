from __future__ import annotations

from typing import Optional, cast, TYPE_CHECKING
from time import monotonic
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.group import Group
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.enums import StoryStatus
from src.models.user import User

if TYPE_CHECKING:
    from aiogram.types import User as TgUser


class SimpleTTLCache:
    """Простой in-memory TTL-кэш для недорогих вычислений (MVP).

    Назначение п.6.3: кэшировать лёгкое состояние (например, текущего игрока)
    для снижения количества одинаковых SQL-запросов при массовых публикациях.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, object]] = {}

    def get(self, key: str) -> Optional[object]:
        item = self._store.get(key)
        if not item:
            return None
        exp_ts, value = item
        if monotonic() > exp_ts:
            # TTL истёк — удаляем и возвращаем None
            self._store.pop(key, None)
            return None
        return cast(Optional[object], value)

    def set(self, key: str, value: object, *, ttl_seconds: float) -> None:
        self._store[key] = (monotonic() + ttl_seconds, value)


# Глобальный кэш для лёгких значений (MVP). Можно заменить на Redis.
light_ttl_cache = SimpleTTLCache()


def invalidate_next_player_display(story_id: int) -> None:
    """Инвалидировать кэш отображения текущего игрока для истории.

    Используется для немедленного обновления после изменений очереди.
    """
    # TTL=0 приведёт к немедленному истечению и очистке при следующем get
    light_ttl_cache.set(f"next_player_display: {story_id}", "", ttl_seconds=0)


def get_or_create_user(
    session: Session, tg_user: "TgUser", *, update_profile: bool = False
) -> User:
    """Найти или создать пользователя по данным Telegram.

    Централизованная утилита для устранения дублирования кода
    поиска/создания пользователя во всех handlers.

    Args:
        session: Сессия SQLAlchemy
        tg_user: Объект пользователя из aiogram
        update_profile: Если True, обновляет username/first_name/last_name
                        для существующих пользователей

    Returns:
        User: Найденный или созданный пользователь
    """
    user: Optional[User] = (
        session.query(User).filter(User.telegram_id == tg_user.id).first()
    )
    if user is None:
        user = User(
            telegram_id=tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            last_name=tg_user.last_name,
        )
        session.add(user)
        session.flush()
    elif update_profile:
        # Мягкое обновление профиля при /start
        user.username = tg_user.username
        user.first_name = tg_user.first_name
        user.last_name = tg_user.last_name
        session.flush()
    return user


def get_user(session: Session, tg_user_id: int) -> Optional[User]:
    """Вернуть пользователя по Telegram ID без авто‑создания."""
    return cast(
        Optional[User],
        session.query(User).filter(User.telegram_id == tg_user_id).first(),
    )


def get_or_create_group(
    session: Session, tg_group_id: int, tg_group_title: str
) -> Group:
    """Найти или создать группу по Telegram ID.

    Централизованная утилита для устранения дублирования кода
    поиска/создания группы во всех handlers.

    Args:
        session: Сессия SQLAlchemy
        tg_group_id: Telegram ID группы
        tg_group_title: Название группы (используется при создании)

    Returns:
        Group: Найденная или созданная группа
    """
    group: Optional[Group] = (
        session.query(Group).filter(Group.telegram_id == tg_group_id).first()
    )
    if group is None:
        group = Group(telegram_id=tg_group_id, title=tg_group_title)
        session.add(group)
        session.flush()
    return group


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


def find_active_story_id_for_user(session: Session, user_id: int) -> Optional[int]:
    """Найти ID активной истории для пользователя по internal user ID.

    Централизованная утилита для устранения дублирования в handlers.

    Args:
        session: Сессия SQLAlchemy
        user_id: Internal ID пользователя (не telegram_id!)

    Returns:
        Optional[int]: ID истории или None
    """
    entry = (
        session.query(QueueEntry)
        .filter(QueueEntry.user_id == user_id)
        .order_by(QueueEntry.created_at.desc())
        .first()
    )
    return entry.story_id if entry else None


def progress_stage_from_rounds(rounds_completed: int, *, max_rounds: int = 10) -> str:
    if rounds_completed <= 2:
        return "завязка"
    if 3 <= rounds_completed <= 5:
        return "развитие"
    if 6 <= rounds_completed <= 7:
        return "кульминация"
    if 8 <= rounds_completed < max_rounds:
        return "завершение"
    if rounds_completed >= max_rounds:
        return "завершение"
    return "развитие"
