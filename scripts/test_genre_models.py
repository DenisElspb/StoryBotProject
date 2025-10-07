"""
Smoke-тест переключения моделей по жанрам.

Запуск (из корня проекта):
  python -m scripts.test_genre_models
"""

from __future__ import annotations

import logging
import os

from src.config import Config
from src.logging_setup import setup_logging
from src.services.ai.factory import build_ai_service


def main() -> None:
    # Убедимся, что используем реальный AI провайдер
    if os.getenv("AI_PROVIDER") == "mock":
        print("⚠️  AI_PROVIDER=mock установлен.")
        print("   Для теста моделей нужен реальный провайдер (openai через Polza.ai).")
        print("   Удалите переменную AI_PROVIDER или установите AI_PROVIDER=openai")
        return

    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.test_genre_models")

    logger.info("=== Начало теста моделей по жанрам ===")
    logger.info("OPENAI_BASE_URL: %s", config.openai_base_url)
    logger.info("OPENAI_MODEL (default): %s", config.openai_model)

    ai = build_ai_service(config)

    # Тестируем разные жанры
    test_cases = [
        ("fantasy", "Герой нашёл волшебный меч."),
        ("sci_fi", "Космический корабль вышел из гиперпространства."),
        ("romance", "Они встретились в кафе."),
        ("horror", "В доме послышался скрип."),
        ("detective", "На месте преступления нашли улику."),
        ("children_stories", "Котёнок отправился в приключение."),
    ]

    for genre_key, idea in test_cases:
        logger.info("\n" + "=" * 60)
        logger.info("Тест жанра: %s", genre_key)
        logger.info("=" * 60)

        try:
            scene = ai.generate_scene_text(
                genre_name=genre_key,
                idea_text=idea,
                canon_text="",
                progress_stage="завязка",
            )
            logger.info("✅ Успешно сгенерирована сцена (%d символов)", len(scene))
            logger.info("Первые 150 символов:\n%s...", scene[:150])
        except Exception as e:
            logger.error(
                "❌ Ошибка генерации для жанра %s: %s", genre_key, e, exc_info=True
            )

    logger.info("\n" + "=" * 60)
    logger.info("=== Тест завершён ===")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
