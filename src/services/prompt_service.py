"""Сервис построения промптов для ИИ.

Основан на шаблонах Jinja2 и данных жанров из GenreManager.
Формирует структурированные подсказки для генерации сцены и обновления канона.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from jinja2 import (  # type: ignore[import-not-found]
    Environment,
    FileSystemLoader,
    StrictUndefined,
)

from .genre_service import GenreManager
from .genre_prompts import GenrePromptsManager, GenrePromptSettings


@dataclass(frozen=True)
class ProgressState:
    """Состояние прогресса истории.

    Attributes:
        stage: Название стадии ("завязка", "развитие", "кульминация", "завершение").
    """

    stage: str


class PromptBuilder:
    """Конструктор промптов на базе Jinja2-шаблонов.

    Генерирует текст system+user для диалога с провайдером ИИ.
    """

    DEFAULT_TEMPLATES_DIR = "prompts/templates"

    def __init__(
        self,
        genre_manager: Optional[GenreManager] = None,
        templates_dir: Optional[str | Path] = None,
        genre_prompts_manager: Optional[GenrePromptsManager] = None,
    ) -> None:
        self._genre_manager = genre_manager or GenreManager()
        self._genre_prompts_manager = genre_prompts_manager or GenrePromptsManager()
        self._templates_dir = (
            Path(templates_dir)
            if templates_dir
            else self._resolve_default_templates_path()
        )
        self._env = Environment(
            loader=FileSystemLoader(str(self._templates_dir)),
            autoescape=False,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    # ----------------------------- Публичное API -----------------------------
    def render_scene_prompt(
        self,
        *,
        genre_name: str,
        idea_text: str,
        canon_text: str,
        progress: ProgressState,
    ) -> str:
        """Рендер основного промпта для генерации сцены.

        Args:
            genre_name: Имя жанра.
            idea_text: Идея игрока (приватно, не публиковать).
            canon_text: Текущий канон (резюме фактов истории).
            progress: Стадия прогресса истории.

        Returns:
            Строка, содержащая инструкции для system+user, готовая к отправке
            в провайдер ИИ одним сообщением или разделением на роли при необходимости.
        """

        genre = self._genre_manager.get(genre_name)
        length = self._genre_manager.scene_length_word_range(genre.scene_length)

        # Получаем жанровые промпты по русскому названию
        genre_title_ru = genre.display_name_ru()
        genre_settings = self._genre_prompts_manager.get_settings_or_default(
            genre_title_ru
        )

        template = self._env.get_template("scene.j2")
        return str(
            template.render(
                genre={
                    "name": genre.name,
                    "tone": genre.tone,
                    "setting": genre.setting,
                    "goal": genre.goal,
                    "scene_length": genre.scene_length,
                    "system_prompt": genre_settings.system_prompt,
                },
                length_range={"min": length["min"], "max": length["max"]},
                idea=idea_text,
                canon=canon_text,
                progress={"stage": progress.stage},
            )
        )

    def render_scene_messages(
        self,
        *,
        genre_name: str,
        idea_text: str,
        canon_text: str,
        progress: ProgressState,
    ) -> list[dict[str, str]]:
        """Возвращает список сообщений [{role, content}] для chat-API."""

        prompt_text = self.render_scene_prompt(
            genre_name=genre_name,
            idea_text=idea_text,
            canon_text=canon_text,
            progress=progress,
        )
        system_text, user_text = self._split_system_user(prompt_text)
        return [
            {"role": "system", "content": system_text},
            {"role": "user", "content": user_text},
        ]

    def get_genre_settings(self, genre_name: str) -> GenrePromptSettings:
        """Получить настройки AI для жанра (temperature, top_p, max_tokens).

        Args:
            genre_name: Системное имя жанра.

        Returns:
            GenrePromptSettings с параметрами модели.
        """
        genre = self._genre_manager.get(genre_name)
        genre_title_ru = genre.display_name_ru()
        return self._genre_prompts_manager.get_settings_or_default(genre_title_ru)

    def render_canon_update_prompt(
        self,
        *,
        prior_canon: str,
        public_scene_text: str,
    ) -> str:
        """Рендер промпта для обновления канона.

        Args:
            prior_canon: Предыдущая версия канона (может быть пустой).
            public_scene_text: Текст опубликованной сцены (без приватных идей).
        """

        template = self._env.get_template("summary.j2")
        return str(
            template.render(prior_canon=prior_canon, public_scene=public_scene_text)
        )

    def render_canon_update_messages(
        self, *, prior_canon: str, public_scene_text: str
    ) -> list[dict[str, str]]:
        """Возвращает сообщения для обновления канона."""
        prompt_text = self.render_canon_update_prompt(
            prior_canon=prior_canon, public_scene_text=public_scene_text
        )
        system_text, user_text = self._split_system_user(prompt_text)
        return [
            {"role": "system", "content": system_text},
            {"role": "user", "content": user_text},
        ]

    def render_canon_digest_prompt(self, *, canon_text: str) -> str:
        """Рендер промпта для короткого дайджеста канона (напоминания игрокам)."""

        template = self._env.get_template("canon_digest.j2")
        return str(template.render(canon=canon_text))

    def render_canon_digest_messages(self, *, canon_text: str) -> list[dict[str, str]]:
        """Возвращает сообщения для генерации дайджеста канона."""
        prompt_text = self.render_canon_digest_prompt(canon_text=canon_text)
        system_text, user_text = self._split_system_user(prompt_text)
        return [
            {"role": "system", "content": system_text},
            {"role": "user", "content": user_text},
        ]

    # ----------------------------- Внутреннее -----------------------------
    def _resolve_default_templates_path(self) -> Path:
        # путь относительно корня проекта, аналогично GenreManager
        service_file = Path(__file__).resolve()
        project_root = service_file.parents[2]
        return project_root / self.DEFAULT_TEMPLATES_DIR

    @staticmethod
    def _split_system_user(rendered: str) -> tuple[str, str]:
        """Извлекает блоки SYSTEM и USER из отрендеренного текста шаблона.

        Формат ожидается такой:
            SYSTEM:\n...\n---\nUSER:\n...
        """

        text = rendered.strip()
        sep = "\n---\n"
        if sep not in text:
            # fallback: всё в user
            return "", text
        system_part, user_part = text.split(sep, 1)
        system_part = system_part.strip()
        user_part = user_part.strip()
        # удаляем префиксы меток, если присутствуют
        if system_part.startswith("SYSTEM:"):
            system_part = system_part[len("SYSTEM:") :].strip()
        if user_part.startswith("USER:"):
            user_part = user_part[len("USER:") :].strip()
        return system_part, user_part
