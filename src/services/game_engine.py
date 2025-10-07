"""GameEngine — основной цикл раунда (MVP).

Назначение:
- Оркестрация шага: принять идею текущего игрока (приватно) → сгенерировать
  публичное продолжение через ИИ → обновить канон → зафиксировать шаги в БД
  → уведомить участников → опубликовать в группу → повернуть очередь.

Ограничения MVP:
- Публикация в Telegram и отправка уведомлений выполняются через переданные
  колбэки. Сервис не держит зависимость от aiogram.
- Валидация идеи выполняется контент‑фильтром на уровне AIService.
- Таймаут и автоисключение обеспечиваются QueueService, вызов из Engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from sqlalchemy.orm import Session

from src.config import Config
from src.models.enums import StepType, StoryStatus
from src.models.step import Step
from src.services.ai.base import AIProviderError
from src.services.ai.content_filter import ContentPolicyError
from src.services.ai.service import AIService
from src.services.queue_service import QueueService
from src.services.story_service import StoryService


PublishCallback = Callable[[int, str, int], None]
"""Тип колбэка публикации публичного текста.

Args:
    story_id: ID истории
    public_text: текст продолжения для публичной группы
    author_user_id: ID пользователя, чья идея легла в основу
"""


NotifyCallback = Callable[[int, str], None]
"""Тип колбэка уведомлений в личку.

Args:
    user_id: кому отправлять
    message: текст уведомления
"""


@dataclass(frozen=True)
class TurnContext:
    story_id: int
    current_user_id: int
    genre_name: str
    progress_stage: str
    turn_started_at: datetime


class GameEngine:
    """Оркестратор игрового цикла для одной истории."""

    def __init__(
        self,
        *,
        session: Session,
        config: Config,
        story_service: Optional[StoryService] = None,
        queue_service: Optional[QueueService] = None,
    ) -> None:
        self._session = session
        self._config = config
        self._stories = story_service or StoryService(session)
        self._queue = queue_service or QueueService(session)

    # ---------------------------- Публичное API ----------------------------
    def process_turn(
        self,
        *,
        ctx: TurnContext,
        idea_text: Optional[str],
        ai: AIService,
        publish_public_text: PublishCallback,
        notify_user: NotifyCallback,
        on_queue_rotated: Optional[Callable[[int], None]] = None,
    ) -> None:
        """Обработать ход текущего игрока.

        Алгоритм:
        1) Проверить таймаут; при таймауте — зарегистрировать пропуск,
           повернуть очередь, уведомить и выйти.
        2) Верифицировать статус истории и наличие текущего игрока.
        3) Сохранить приватную идею в `Step` типа USER_IDEA_PRIVATE.
        4) Сгенерировать публичный текст через `AIService` с учётом канона и прогресса.
        5) Сохранить `Step` типа AI_CONTINUATION с публичным текстом.
        6) Обновить канон через `StoryService.update_canon_via_ai`.
        7) Сбросить счётчик пропусков, повернуть очередь, пересчитать прогресс.
        8) Опубликовать публичный текст и уведомить участников.
        """

        # 1) Таймаут и ротация
        rotated = self._queue.rotate_on_timeout(
            story_id=ctx.story_id,
            current_user_id=ctx.current_user_id,
            turn_started_at=ctx.turn_started_at,
            timeout_hours=self._config.story_timeout_hours,
        )
        if rotated is not None:
            # Оповещение об автопропуске текущего пользователя
            notify_user(
                ctx.current_user_id,
                "Ваш ход пропущен из‑за таймаута, вы перемещены в конец очереди.",
            )
            # Уведомим следующего игрока через колбэк (будет выполнено в хендлере)
            if on_queue_rotated is not None:
                on_queue_rotated(ctx.story_id)
            self._session.flush()
            return

        # 2) Проверки статуса истории
        story = self._stories.get_by_id(ctx.story_id)
        if story.status != StoryStatus.ACTIVE:
            notify_user(ctx.current_user_id, "История уже не активна.")
            return

        # Текущий игрок должен совпадать с головой очереди
        head = self._queue.get_current_player(ctx.story_id)
        if head is None or head.user_id != ctx.current_user_id:
            notify_user(ctx.current_user_id, "Сейчас не ваш ход.")
            return

        if not idea_text or not idea_text.strip():
            notify_user(ctx.current_user_id, "Идея пуста. Отправьте текст идеи.")
            return

        # 3) Сохраняем приватную идею как шаг
        next_order = self._calc_next_order_index(ctx.story_id)
        idea_step = Step(
            story_id=ctx.story_id,
            order_index=next_order,
            step_type=StepType.USER_IDEA_PRIVATE,
            user_idea_private=idea_text.strip(),
            public_text=None,
            author_user_id=ctx.current_user_id,
        )
        self._session.add(idea_step)
        self._session.flush()

        # 4) Генерация публичного текста сцены
        canon_text = self._stories.get_canon_text(ctx.story_id)
        try:
            public_scene = ai.generate_scene_text(
                genre_name=ctx.genre_name,
                idea_text=idea_text.strip(),
                canon_text=canon_text,
                progress_stage=ctx.progress_stage,
            )
            # Проверяем, что AI вернул непустой текст
            if not public_scene or not public_scene.strip():
                raise AIProviderError("AI returned empty scene text")
        except ContentPolicyError as exc:
            notify_user(ctx.current_user_id, f"Идея отклонена: {exc}")
            # Откатываем сохранённую идею, чтобы не хранить нарушающий контент
            self._session.rollback()
            return

        # 5) Фиксируем публичный шаг от ИИ
        ai_step = Step(
            story_id=ctx.story_id,
            order_index=next_order + 1,
            step_type=StepType.AI_CONTINUATION,
            user_idea_private=None,
            public_text=public_scene,
            author_user_id=None,
        )
        self._session.add(ai_step)
        self._session.flush()

        # 6) Обновляем канон
        self._stories.update_canon_via_ai(
            story_id=ctx.story_id, ai=ai, public_scene_text=public_scene
        )

        # 7) Сброс пропусков, ротация, прогресс
        self._queue.reset_skip_counter(ctx.story_id, ctx.current_user_id)
        self._queue.move_first_to_end(ctx.story_id)
        self._stories.recalc_progress(ctx.story_id)
        self._session.flush()

        # 8) Публикация и уведомления
        publish_public_text(ctx.story_id, public_scene, ctx.current_user_id)
        notify_user(
            ctx.current_user_id,
            "Ваш ход завершён: идея учтена, продолжение опубликовано в группе.",
        )

    # ----------------------------- Вспомогательное -----------------------------
    def _calc_next_order_index(self, story_id: int) -> int:
        # Порядок — последовательный, 1..N
        last = 0
        for step in self._stories.get_by_id(story_id).steps:
            if step.order_index > last:
                last = step.order_index
        return last + 1
