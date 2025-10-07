"""
Фасад AIService: собирает промпты и вызывает провайдера ИИ.
"""

from __future__ import annotations

import logging
from typing import Optional

from src.config import Config
from src.services.prompt_service import PromptBuilder, ProgressState

from .base import AIProvider
from .model_router import ModelRouter
from .content_filter import ContentFilter, ContentPolicyError


class AIService:
    """Сервис работы с ИИ: генерация сцены и обновления канона."""

    def __init__(
        self,
        *,
        config: Config,
        provider: AIProvider,
        prompt_builder: Optional[PromptBuilder] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._config = config
        self._provider = provider
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._logger = logger or logging.getLogger(__name__)
        self._filter = ContentFilter()

        # Дефолтные параметры генерации (на случай, если жанровые не найдены)
        self._default_temperature: float = 0.7
        self._default_max_tokens: int = 1000
        self._default_top_p: float = 1.0

        # Маршрутизатор моделей по жанрам
        # (CSV prompts/updated_story_parameters_table.csv)
        self._model_router = ModelRouter()

    # ------------------------- Публичные методы -------------------------
    def generate_scene_text(
        self,
        *,
        genre_name: str,
        idea_text: str,
        canon_text: str,
        progress_stage: str,
    ) -> str:
        # Предварительная модерация идеи
        result = self._filter.check_text(idea_text)
        if not result.allowed:
            raise ContentPolicyError(
                f"Идея отклонена контент‑фильтром: {result.reason}"
            )

        messages = self._prompt_builder.render_scene_messages(
            genre_name=genre_name,
            idea_text=idea_text,
            canon_text=canon_text,
            progress=ProgressState(stage=progress_stage),
        )

        # Получаем жанровые параметры AI
        genre_settings = self._prompt_builder.get_genre_settings(genre_name)

        # Polza/совместимые шлюзы: динамически подставляем модель по жанру
        try:
            # Перечитываем таблицу на каждом запросе,
            # чтобы подхватывать обновления без рестарта
            self._model_router.reload()
            genre_obj = self._prompt_builder._genre_manager.get(genre_name)
            genre_ru = genre_obj.display_name_ru()
            model_info = self._model_router.get_model_for_genre(genre_ru)

            if model_info and hasattr(self._provider, "set_model"):
                # Формируем полное имя модели: provider/model
                full_model = f"{model_info.provider}/{model_info.model}"
                self._provider.set_model(full_model)  # type: ignore[attr-defined]

                if self._logger.isEnabledFor(logging.INFO):
                    self._logger.info(
                        "AI model selected for genre '%s' (%s): %s",
                        genre_name,
                        genre_ru,
                        full_model,
                    )
            else:
                if self._logger.isEnabledFor(logging.WARNING):
                    self._logger.warning(
                        "Model not found for genre '%s' (%s), using default",
                        genre_name,
                        genre_ru,
                    )
        except Exception as e:
            # Не падаем, если таблица отсутствует или иное
            if self._logger.isEnabledFor(logging.WARNING):
                self._logger.warning("Failed to load model from CSV: %s", e)

        text = self._provider.generate_scene(
            messages=messages,
            temperature=genre_settings.temperature,
            max_tokens=genre_settings.max_tokens,
            top_p=genre_settings.top_p,
        )

        # Пост‑модерация ответа ИИ
        post = self._filter.check_text(text)
        if not post.allowed:
            raise ContentPolicyError(
                f"Ответ ИИ отклонён контент‑фильтром: {post.reason}"
            )

        return text

    def update_canon_text(self, *, prior_canon: str, public_scene_text: str) -> str:
        # Предварительная модерация публичного текста сцены
        result = self._filter.check_text(public_scene_text)
        if not result.allowed:
            raise ContentPolicyError(
                f"Публичный текст отклонён контент‑фильтром: {result.reason}"
            )

        messages = self._prompt_builder.render_canon_update_messages(
            prior_canon=prior_canon, public_scene_text=public_scene_text
        )
        text = self._provider.update_canon(
            messages=messages,
            temperature=self._default_temperature,
            max_tokens=self._default_max_tokens,
            top_p=self._default_top_p,
        )

        post = self._filter.check_text(text)
        if not post.allowed:
            raise ContentPolicyError(
                f"Ответ ИИ отклонён контент‑фильтром: {post.reason}"
            )
        return text
