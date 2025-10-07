"""Сервис управления историями (создание, завершение, канон, прогресс).

Ограничения MVP:
- Создание истории инициируется из группового чата (`/newstory`), инициатор
  далее будет администратором на уровне handler'ов (не здесь).
- Один пользователь может участвовать только в одной активной истории —
  это правило обеспечивается через очередь (`QueueService`) и уникальные индексы.

Сервис не меняет схему БД. Все операции — через Session, без скрытых коммитов.
"""

from __future__ import annotations

from typing import Optional, Sequence, cast

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from src.models.enums import StoryStatus, StepType
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.step import Step
from src.services.ai.service import AIService


class StoryNotFoundError(LookupError):
    """История не найдена."""


class StoryService:
    """Бизнес‑логика управления историями.

    Не выполняет внешних побочных эффектов (публикация в Telegram и т.п.).
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------- Чтение/выборки -------------------------
    def get_by_id(self, story_id: int) -> Story:
        story = cast(Optional[Story], self._session.get(Story, story_id))
        if story is None:
            raise StoryNotFoundError(f"История id={story_id} не найдена")
        return story

    def try_get_by_id(self, story_id: int) -> Optional[Story]:
        return cast(Optional[Story], self._session.get(Story, story_id))

    def list_by_group(
        self, group_id: int, *, active_only: bool = True
    ) -> Sequence[Story]:
        stmt = select(Story).where(Story.group_id == group_id)
        if active_only:
            stmt = stmt.where(Story.status == StoryStatus.ACTIVE)
        stmt = stmt.order_by(Story.created_at.desc())
        return list(self._session.scalars(stmt).all())

    # --------------------------- Создание ----------------------------
    def create_story(
        self,
        *,
        title: str,
        description: Optional[str],
        group_id: Optional[int],
        genre: str = "fantasy",
    ) -> Story:
        """Создать черновик истории, сразу активируем в MVP.

        Причина: в MVP история начинается сразу после команды `/newstory`.

        Args:
            title: Название истории
            description: Описание истории (опционально)
            group_id: ID группы, где публикуется история
            genre: Системное имя жанра (fantasy, horror, sci_fi и т.д.)
        """

        story = Story(
            title=title.strip(),
            description=(description or None),
            group_id=group_id,
            status=StoryStatus.ACTIVE,
            canon_summary=None,
            rounds_completed=0,
            genre=genre,
        )
        self._session.add(story)
        # flush чтобы получить id и использовать сразу же при необходимости
        self._session.flush()
        return story

    # ------------------------- Завершение ----------------------------
    def complete_story(self, story_id: int) -> Story:
        """Перевести историю в статус COMPLETED и очистить очередь.

        Используется, когда игровой цикл дошёл до финала.
        """

        story = self.get_by_id(story_id)
        story.status = StoryStatus.COMPLETED

        # Очистим очередь, чтобы пользователь больше не считался участником
        self._session.query(QueueEntry).filter(QueueEntry.story_id == story.id).delete()
        self._session.flush()
        return story

    # ------------------------- Канон/прогресс ------------------------
    def get_canon_text(self, story_id: int) -> str:
        story = self.get_by_id(story_id)
        return story.canon_summary or ""

    def update_canon_text(self, story_id: int, new_canon: str) -> Story:
        """Обновить канон истории. Обрезаем до 800 слов (MVP).

        Сервис уровня домена лишь применяет ограничение размера.
        Генерация текста канона лежит на AIService (внешний вызов).
        """

        story = self.get_by_id(story_id)
        story.canon_summary = self._truncate_words(new_canon, max_words=800)
        self._session.flush()
        return story

    def update_canon_via_ai(
        self,
        *,
        story_id: int,
        ai: AIService,
        public_scene_text: str,
    ) -> Story:
        """Обновить канон, используя `AIService` и применив ограничение в 800 слов.

        Сервис получает текущий канон, просит ИИ обновить его на основе
        публичного текста сцены (без приватных идей), затем сохраняет обрезанную
        версию в модель.
        """

        story = self.get_by_id(story_id)
        prior_canon = story.canon_summary or ""
        new_canon_full = ai.update_canon_text(
            prior_canon=prior_canon, public_scene_text=public_scene_text
        )
        story.canon_summary = self._truncate_words(new_canon_full, max_words=800)
        self._session.flush()
        return story

    def recalc_progress(self, story_id: int) -> Story:
        """Пересчитать прогресс истории на основе количества опубликованных сцен ИИ.

        В MVP измеряем прогресс как количество шагов с типом AI_CONTINUATION.
        """

        story = self.get_by_id(story_id)
        stmt = (
            select(func.count(Step.id))
            .where(Step.story_id == story_id)
            .where(Step.step_type == StepType.AI_CONTINUATION)
        )
        count = int(self._session.execute(stmt).scalar_one() or 0)
        story.rounds_completed = count
        self._session.flush()
        return story

    # --------------------------- Утилиты -----------------------------
    @staticmethod
    def _truncate_words(text: str, *, max_words: int) -> str:
        words = (text or "").strip().split()
        if len(words) <= max_words:
            return " ".join(words)
        return " ".join(words[:max_words])
