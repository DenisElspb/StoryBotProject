"""
Dev‑скрипт для smoke‑теста AIService без Telegram.

Запуск (из корня проекта):
  python -m scripts.smoke_ai

Требуется переменная окружения OPENAI_API_KEY.
Модель берётся из Config (по умолчанию gpt-5-mini).
"""

from __future__ import annotations

import logging
import os

from src.config import Config
from src.logging_setup import setup_logging
from src.services.ai.factory import build_ai_service


def main() -> None:
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.smoke_ai")

    # Базовые входные данные для быстрого теста
    genre_name = os.getenv("SMOKE_GENRE", "fantasy")
    idea_text = os.getenv(
        "SMOKE_IDEA",
        "Герой находит древний ключ и понимает, что он от ворот под горой.",
    )
    prior_canon = os.getenv(
        "SMOKE_CANON", "Краткое резюме предыдущих событий отсутствует."
    )

    ai = build_ai_service(config)

    logger.info("Smoke: generate scene | genre=%s", genre_name)
    scene_text = ai.generate_scene_text(
        genre_name=genre_name,
        idea_text=idea_text,
        canon_text=prior_canon,
        progress_stage="развитие",
    )
    print("\n===== SCENE =====\n")
    print(scene_text)

    logger.info("Smoke: update canon")
    canon_text = ai.update_canon_text(
        prior_canon=prior_canon, public_scene_text=scene_text
    )
    print("\n===== CANON =====\n")
    print(canon_text)


if __name__ == "__main__":
    main()
