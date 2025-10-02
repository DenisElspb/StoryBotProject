"""Сервис управления очередью участников.

Ограничения MVP:
- Один пользователь не может состоять более чем в одной активной истории одновременно.
- Учёт пропусков хранится в БД в поле consecutive_skips.
"""

from __future__ import annotations
from datetime import datetime, timedelta
from typing import List, Optional, cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.queue import QueueEntry
from src.models.story import Story
from src.services.utils import invalidate_next_player_display


class QueueConstraintError(Exception):
    """Ошибка нарушения ограничений очереди (бизнес-правила MVP)."""


class QueueService:
    def __init__(self, session: Session) -> None:
        self._session = session

    # --------------------------- Чтение ----------------------------
    def list_story_queue(self, story_id: int) -> List[QueueEntry]:
        """Список участников очереди истории по возрастанию позиции."""
        stmt = (
            select(QueueEntry)
            .where(QueueEntry.story_id == story_id)
            .order_by(QueueEntry.position.asc(), QueueEntry.created_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def get_current_player(self, story_id: int) -> Optional[QueueEntry]:
        """Текущий игрок (минимальная позиция) или None, если очередь пуста."""
        stmt = (
            select(QueueEntry)
            .where(QueueEntry.story_id == story_id)
            .order_by(QueueEntry.position.asc(), QueueEntry.created_at.asc())
            .limit(1)
        )
        return cast(Optional[QueueEntry], self._session.scalars(stmt).first())

    def user_has_any_active_membership(self, user_id: int) -> bool:
        """Проверить, состоит ли пользователь в какой-либо очереди (активной истории).

        В MVP наличие записи в `queue_entries` трактуем как участие в активной истории.
        """
        stmt = select(QueueEntry.id).where(QueueEntry.user_id == user_id).limit(1)
        return self._session.execute(stmt).scalar_one_or_none() is not None

    def get_queue_count(self, story_id: int) -> int:
        """Получить текущее количество участников в очереди истории.

        Централизованный метод для устранения дублирования запросов count.

        Args:
            story_id: ID истории

        Returns:
            int: Количество участников в очереди
        """
        stmt = select(func.count(QueueEntry.id)).where(QueueEntry.story_id == story_id)
        return int(self._session.execute(stmt).scalar_one() or 0)

    def is_queue_full(self, story_id: int, max_size: int) -> bool:
        """Проверить, достигнут ли лимит размера очереди.

        Args:
            story_id: ID истории
            max_size: Максимальный размер очереди

        Returns:
            bool: True если очередь полная, False иначе
        """
        return self.get_queue_count(story_id) >= max_size

    # --------------------------- Добавление ------------------------
    def add_user_to_story_queue(self, story_id: int, user_id: int) -> QueueEntry:
        """Добавить пользователя в конец очереди истории с ограничениями MVP.

        - Если пользователь уже состоит в любой очереди, бросаем QueueConstraintError.
        - Позиция назначается как (max(position) + 1) в пределах истории.
        - На уровне БД действуют уникальные ограничения для дополнительной защиты.
        """
        if self.user_has_any_active_membership(user_id=user_id):
            msg = (
                "В MVP пользователь не может участвовать "
                "более чем в одной активной истории."
            )
            raise QueueConstraintError(msg)

        next_pos = self._next_position(story_id)
        entry = QueueEntry(story_id=story_id, user_id=user_id, position=next_pos)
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

        # Инвалидируем кэш текущего игрока — состав очереди изменился
        invalidate_next_player_display(story_id)
        return entry

    # --------------------------- Удаление --------------------------
    def remove_user_from_story_queue(self, story_id: int, user_id: int) -> bool:
        """Удалить пользователя из очереди истории. Возвращает True, если удалён.

        После удаления выполняется перекомпоновка позиций (1..N без дырок).
        """
        stmt = select(QueueEntry).where(
            (QueueEntry.story_id == story_id) & (QueueEntry.user_id == user_id)
        )
        entry = self._session.scalars(stmt).first()
        if entry is None:
            return False

        self._session.delete(entry)
        self._session.flush()

        # Сдвигаем позиции выше удалённой на -1
        self._compact_positions_after_removal(story_id=story_id)

        # Если очередь опустела — удаляем историю целиком (каскадно)
        remaining_count_stmt = select(func.count(QueueEntry.id)).where(
            QueueEntry.story_id == story_id
        )
        remaining = int(self._session.execute(remaining_count_stmt).scalar_one() or 0)
        if remaining == 0:
            story = self._session.get(Story, story_id)
            if story is not None:
                self._session.delete(story)
                self._session.flush()
        # Инвалидируем кэш текущего игрока — состав очереди изменился
        invalidate_next_player_display(story_id)
        return True

    # --------------------------- Ротация ---------------------------
    def move_first_to_end(self, story_id: int) -> Optional[QueueEntry]:
        """Переместить первого участника в конец очереди с нормализацией позиций.

        Если очередь пуста — возвращает None.
        """
        entries = self.list_story_queue(story_id)
        if not entries:
            return None

        first = entries.pop(0)
        entries.append(first)
        # Переназначаем позиции 1..N
        for index, entry in enumerate(entries, start=1):
            if entry.position != index:
                entry.position = index
        self._session.flush()
        # Инвалидируем кэш текущего игрока — ротация
        invalidate_next_player_display(story_id)
        return first

    # -------------------------- Таймауты ---------------------------
    def is_turn_timed_out(
        self, *, turn_started_at: datetime, timeout_hours: int
    ) -> bool:
        """Проверка таймаута хода по константе MVP (часы)."""
        return datetime.now(tz=turn_started_at.tzinfo) >= turn_started_at + timedelta(
            hours=timeout_hours
        )

    def rotate_on_timeout(
        self,
        *,
        story_id: int,
        current_user_id: int,
        turn_started_at: datetime,
        timeout_hours: int,
    ) -> Optional[QueueEntry]:
        """Если ход протух по таймауту — фиксируем пропуск и крутим очередь.

        Возвращает запись участника, перемещённого в конец, либо None,
        если таймаут не наступил или очередь пуста.
        """
        if not self.is_turn_timed_out(
            turn_started_at=turn_started_at, timeout_hours=timeout_hours
        ):
            return None

        count = self.register_skip(story_id=story_id, user_id=current_user_id)
        # На третьем пропуске пользователь уже удалён — дополнительная ротация не нужна
        if count >= 3:
            return None
        return self.move_first_to_end(story_id)

    # --------------------- Учёт пропусков (MVP) --------------------
    def register_skip(self, story_id: int, user_id: int) -> int:
        """Зарегистрировать пропуск хода. Возвращает текущее значение.

        Счётчик хранится в БД в поле consecutive_skips.
        При достижении 3 пропусков подряд пользователь удаляется автоматически.
        """
        stmt = select(QueueEntry).where(
            (QueueEntry.story_id == story_id) & (QueueEntry.user_id == user_id)
        )
        entry = self._session.scalars(stmt).first()
        if entry is None:
            return 0

        entry.consecutive_skips += 1
        new_value: int = int(entry.consecutive_skips)
        self._session.flush()

        if new_value >= 3:
            # автоисключение
            self.remove_user_from_story_queue(story_id=story_id, user_id=user_id)
            # remove_user... уже инвалидирует кэш
        return new_value

    def reset_skip_counter(self, story_id: int, user_id: int) -> None:
        """Сбросить счётчик пропусков (например, после успешного хода)."""
        stmt = select(QueueEntry).where(
            (QueueEntry.story_id == story_id) & (QueueEntry.user_id == user_id)
        )
        entry = self._session.scalars(stmt).first()
        if entry is not None:
            entry.consecutive_skips = 0
            self._session.flush()
        # На всякий случай инвалидируем (на ход влияет косвенно)
        invalidate_next_player_display(story_id)

    # --------------------------- Утилиты ---------------------------
    def _next_position(self, story_id: int) -> int:
        """Следующая позиция в очереди истории (max(position) + 1)."""
        stmt = select(func.max(QueueEntry.position)).where(
            QueueEntry.story_id == story_id
        )
        max_pos = self._session.execute(stmt).scalar_one_or_none()
        return int(max_pos or 0) + 1

    def _compact_positions_after_removal(self, *, story_id: int) -> None:
        """Сдвиг позиций после удаления записи, чтобы не было дырок.

        removed_position не используется в текущей реализации, параметр убран.
        """
        entries = self.list_story_queue(story_id)
        # Переназначаем позиции 1..N последовательно
        for index, entry in enumerate(entries, start=1):
            if entry.position != index:
                entry.position = index
        self._session.flush()
