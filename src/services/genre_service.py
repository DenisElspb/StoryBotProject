"""Сервис управления жанрами и их параметрами.

Загрузка конфигурации жанров из YAML (`prompts/genres.yaml`),
валидация и предоставление удобного API для доступа к жанрам.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, MutableMapping, Optional

import yaml


@dataclass(frozen=True)
class Genre:
    """Модель жанра для использования в промптах ИИ.

    Attributes:
        name: Системное имя жанра (ключ в YAML).
        tone: Тон повествования (например, "epic", "tense").
        setting: Сеттинг (например, "medieval_fantasy", "space_opera").
        goal: Цель сцены (например, "exploration", "survival").
        scene_length: Предпочтительная длина сцены: short | medium | long.
    """

    name: str
    tone: str
    setting: str
    goal: str
    scene_length: str
    title_ru: str | None = None

    def to_prompt_params(self) -> Mapping[str, str]:
        """Возвращает параметры жанра для подстановки в промпт."""

        return {
            "genre": self.name,
            "tone": self.tone,
            "setting": self.setting,
            "goal": self.goal,
            "scene_length": self.scene_length,
        }

    def display_name_ru(self) -> str:
        """Возвращает локализованное имя жанра (русское), если задано.

        Падает обратно к системному имени при отсутствии локализации.
        """

        return (self.title_ru or self.name).strip()


class GenreNotFoundError(KeyError):
    """Ошибка: запрошенный жанр не найден."""


class GenreManager:
    """Загрузчик и провайдер жанров из YAML.

    По умолчанию ищет файл `prompts/genres.yaml` относительно корня проекта.
    """

    DEFAULT_FILENAME = "prompts/genres.yaml"
    VALID_SCENE_LENGTHS = {"short", "medium", "long"}

    def __init__(self, yaml_path: Optional[str | Path] = None) -> None:
        """Инициализация менеджера.

        Args:
            yaml_path: Путь к YAML-файлу жанров. Если не задан,
                используется `prompts/genres.yaml` в корне проекта.
        """

        self._yaml_path: Path = (
            Path(yaml_path)
            if yaml_path is not None
            else self._resolve_default_yaml_path()
        )
        self._defaults: Dict[str, object] = {}
        self._genres: Dict[str, Genre] = {}
        self._default_scene_length: str = "medium"
        self.reload()

    # ------------------------- Публичное API -------------------------
    def get(self, name: str) -> Genre:
        """Возвращает жанр по имени или выбрасывает `GenreNotFoundError`."""

        try:
            return self._genres[name]
        except KeyError as exc:  # pragma: no cover - простая ветка
            raise GenreNotFoundError(name) from exc

    def try_get(self, name: str) -> Optional[Genre]:
        """Возвращает жанр по имени или None, если не найден."""

        return self._genres.get(name)

    def list(self) -> List[Genre]:
        """Возвращает список всех жанров (отсортирован по имени)."""

        return [self._genres[name] for name in sorted(self._genres.keys())]

    def list_names(self) -> List[str]:
        """Возвращает список имён жанров (отсортирован)."""

        return sorted(self._genres.keys())

    def default_scene_length(self) -> str:
        """Возвращает длину сцены по умолчанию (short|medium|long)."""

        return self._default_scene_length

    def reload(self) -> None:
        """Перечитывает YAML и пересобирает список жанров с валидацией."""

        raw = self._read_yaml(self._yaml_path)
        self._apply_config(raw)

    # ---------------------- Утилиты длины сцены ----------------------
    def scene_length_ranges(self) -> Dict[str, Dict[str, int]]:
        """Возвращает словарь диапазонов слов для short/medium/long.

        Пример результата:
            {
                "short": {"min": 150, "max": 250},
                "medium": {"min": 300, "max": 500},
                "long": {"min": 600, "max": 900},
            }
        """

        raw_sl = self._defaults.get("scene_length", {})
        result: Dict[str, Dict[str, int]] = {}
        if isinstance(raw_sl, dict):
            for key, value in raw_sl.items():
                if not isinstance(key, str):
                    continue
                try:
                    min_v, max_v = self._parse_range_to_ints(str(value))
                    result[key] = {"min": min_v, "max": max_v}
                except ValueError:
                    continue
        return result

    def scene_length_word_range(self, length_key: str) -> Dict[str, int]:
        """Возвращает диапазон слов для указанной длины сцены.

        Если ключ неизвестен, используется значение по умолчанию.
        """

        ranges = self.scene_length_ranges()
        if length_key not in ranges:
            length_key = self._default_scene_length
        return ranges.get(
            length_key, ranges.get(self._default_scene_length, {"min": 300, "max": 500})
        )

    # ------------------------- Внутренняя логика -------------------------
    def _resolve_default_yaml_path(self) -> Path:
        # `.../src/services/genre_service.py` -> корень проекта
        service_file = Path(__file__).resolve()
        project_root = service_file.parents[2]
        return project_root / self.DEFAULT_FILENAME

    @staticmethod
    def _read_yaml(path: Path) -> MutableMapping[str, object]:
        if not path.exists():
            raise FileNotFoundError(f"Файл жанров не найден: {path}")
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            if not isinstance(data, dict):
                raise ValueError("genres.yaml должен содержать mapping верхнего уровня")
            return data  # type: ignore[return-value]

    def _apply_config(self, raw: Mapping[str, object]) -> None:
        self._defaults = self._parse_defaults(raw.get("defaults", {}))
        self._default_scene_length = self._parse_default_scene_length(
            raw.get("default_scene_length")
        )
        self._genres = self._parse_genres(raw.get("genres", {}))
        if not self._genres:
            raise ValueError("В конфигурации не определено ни одного жанра")

    def _parse_defaults(self, node: object) -> Dict[str, object]:
        if not isinstance(node, dict):
            raise ValueError("defaults должен быть mapping")

        # scene_length mapping (числовые диапазоны носят справочный характер)
        scene_length = node.get("scene_length", {})
        if not isinstance(scene_length, dict):
            raise ValueError("defaults.scene_length должен быть mapping")

        # Обязательные базовые поля могут иметь дефолты
        tone = str(node.get("tone", "neutral"))
        setting = str(node.get("setting", "generic"))
        goal = str(node.get("goal", "continue_story"))

        return {
            "tone": tone,
            "setting": setting,
            "goal": goal,
            "scene_length": scene_length,
        }

    def _parse_default_scene_length(self, node: object) -> str:
        value = str(node or "medium").strip().lower()
        if value not in self.VALID_SCENE_LENGTHS:
            value = "medium"
        return value

    def _parse_genres(self, node: object) -> Dict[str, Genre]:
        if not isinstance(node, dict):
            raise ValueError("genres должен быть mapping жанров")

        genres: Dict[str, Genre] = {}
        for name, cfg in node.items():
            if not isinstance(cfg, dict):
                raise ValueError(f"Жанр '{name}' должен быть mapping параметров")

            tone = str(cfg.get("tone", self._defaults["tone"]))
            setting = str(cfg.get("setting", self._defaults["setting"]))
            goal = str(cfg.get("goal", self._defaults["goal"]))

            # scene_length: ограничиваем допустимыми значениями
            scene_length = (
                str(cfg.get("scene_length", self._default_scene_length)).strip().lower()
            )
            if scene_length not in self.VALID_SCENE_LENGTHS:
                scene_length = self._default_scene_length

            genres[str(name)] = Genre(
                name=str(name),
                tone=tone,
                setting=setting,
                goal=goal,
                scene_length=scene_length,
                title_ru=str(cfg.get("title_ru"))
                if cfg.get("title_ru") is not None
                else None,
            )

        return genres

    # ------------------------- Вспомогательные -------------------------
    @staticmethod
    def _parse_range_to_ints(raw: str) -> tuple[int, int]:
        """Парсит строку вида "150-250" в пару целых (min, max)."""

        s = raw.strip().replace("\u2013", "-").replace("\u2014", "-")
        parts = [p for p in s.split("-") if p.strip()]
        if len(parts) != 2:
            raise ValueError(f"Некорректный диапазон: {raw}")
        min_v = int(parts[0].strip())
        max_v = int(parts[1].strip())
        if min_v > max_v:
            min_v, max_v = max_v, min_v
        return min_v, max_v
