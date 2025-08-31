"""Сервис управления очередью участников.

Ограничения MVP:
- Один пользователь не может состоять более чем в одной активной истории одновременно.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.queue import QueueEntry


class QueueConstraintError(Exception):
    """Ошибка нарушения ограничений очереди (бизнес-правила MVP)."""


class QueueService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def user_has_any_active_membership(self, user_id: int) -> bool:
        """Проверить, состоит ли пользователь в какой-либо очереди (активной истории).

        В MVP наличие записи в `queue_entries` трактуем как участие в активной истории.
        """
        stmt = select(QueueEntry.id).where(QueueEntry.user_id == user_id).limit(1)
        return self._session.execute(stmt).scalar_one_or_none() is not None

    def add_user_to_story_queue(
        self, story_id: int, user_id: int, position: int
    ) -> QueueEntry:
        """Добавить пользователя в очередь истории с ограничениями MVP.

        - Если пользователь уже состоит в любой очереди, бросить QueueConstraintError.
        - Иначе создать запись. На уровне БД действует уникальный индекс,
          который дополнительно защитит от гонок и нарушения правил.
        """
        if self.user_has_any_active_membership(user_id=user_id):
            msg = (
                "В MVP пользователь не может участвовать "
                "более чем в одной активной истории."
            )
            raise QueueConstraintError(msg)

        entry = QueueEntry(story_id=story_id, user_id=user_id, position=position)
        self._session.add(entry)
        try:
            self._session.flush()
        except IntegrityError as exc:  # страхуемся уникальными ограничениями
            self._session.rollback()
            err = (
                "Нарушено ограничение участия: проверьте активные истории "
                "пользователя."
            )
            raise QueueConstraintError(err) from exc

        return entry
