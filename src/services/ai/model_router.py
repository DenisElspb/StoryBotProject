"""Маршрутизация моделей по жанру на основе CSV-таблицы.

Ожидаемый CSV: prompts/updated_story_parameters_table.csv
Формат: "Жанр,Рекомендуемая модель"

Примеры значений модели:
  - openai/gpt-5
  - anthropic/claude-opus-4.1
  - google/gemini-2.5-flash
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import csv


@dataclass(frozen=True)
class ModelInfo:
    provider: str
    model: str


class ModelRouter:
    """Загрузчик CSV и провайдер модели по русскому названию жанра."""

    DEFAULT_CSV_PATH = "prompts/updated_story_parameters_table.csv"

    def __init__(self, csv_path: Optional[str | Path] = None) -> None:
        self._csv_path = (
            Path(csv_path) if csv_path is not None else self._resolve_default_path()
        )
        self._mapping: Dict[str, ModelInfo] = {}
        self.reload()

    def _resolve_default_path(self) -> Path:
        service_file = Path(__file__).resolve()
        project_root = service_file.parents[3]
        return project_root / self.DEFAULT_CSV_PATH

    def reload(self) -> None:
        """Перезагрузить маппинг жанров на модели из CSV."""
        import logging

        logger = logging.getLogger(__name__)

        mapping: Dict[str, ModelInfo] = {}
        try:
            with self._csv_path.open("r", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                # Ожидаем колонки: Жанр, Рекомендуемая модель
                for row in reader:
                    # Берём значения из CSV как есть (кроме обрезки пробелов по краям)
                    genre_ru = (row.get("Жанр") or "").strip()
                    full = (row.get("Рекомендуемая модель") or "").strip()
                    if not genre_ru or not full or "/" not in full:
                        continue
                    provider, model = full.split("/", 1)
                    # Никакой нормализации — используем точные значения из CSV
                    mapping[genre_ru] = ModelInfo(
                        provider=provider.strip(),
                        model=model.strip(),
                    )
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(
                            "Loaded model mapping: %s -> %s/%s",
                            genre_ru,
                            provider.strip(),
                            model.strip(),
                        )
            self._mapping = mapping
            if logger.isEnabledFor(logging.INFO):
                logger.info("ModelRouter loaded %d genre mappings", len(mapping))
        except Exception as e:
            logger.error("Failed to load CSV from %s: %s", self._csv_path, e)
            raise

    def get_model_for_genre(self, genre_title_ru: str) -> Optional[ModelInfo]:
        return self._mapping.get(genre_title_ru)
