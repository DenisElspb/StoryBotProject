"""
Проверка загрузки маппинга моделей из CSV.

Запуск (из корня проекта):
  python -m scripts.check_model_mapping
"""

from __future__ import annotations

import logging

from src.logging_setup import setup_logging
from src.config import Config
from src.services.ai.model_router import ModelRouter
from src.services.genre_service import GenreManager


def main() -> None:
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.check_model_mapping")

    logger.info("=== Проверка маппинга моделей ===")

    # Загружаем маппинг
    router = ModelRouter()
    logger.info("CSV путь: %s", router._csv_path)

    # Проверяем все жанры
    gm = GenreManager()

    logger.info("\nПроверка маппинга для всех жанров:")
    logger.info("-" * 60)

    for genre_key in [
        "fantasy",
        "sci_fi",
        "romance",
        "horror",
        "detective",
        "children_stories",
    ]:
        genre = gm.get(genre_key)
        genre_ru = genre.display_name_ru()
        model_info = router.get_model_for_genre(genre_ru)

        if model_info:
            full_model = f"{model_info.provider}/{model_info.model}"
            logger.info("✅ %s (%s) -> %s", genre_key, genre_ru, full_model)
        else:
            logger.warning("❌ %s (%s) -> НЕ НАЙДЕНА", genre_key, genre_ru)

    logger.info("-" * 60)
    logger.info("\nВсего загружено маппингов: %d", len(router._mapping))

    logger.info("\nСодержимое маппинга:")
    for genre_ru, model_info in router._mapping.items():
        logger.info("  '%s' -> %s/%s", genre_ru, model_info.provider, model_info.model)

    logger.info("\n=== Проверка завершена ===")


if __name__ == "__main__":
    main()
