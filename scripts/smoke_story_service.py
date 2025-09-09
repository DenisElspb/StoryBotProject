"""
Smoke-тест StoryService без Telegram.

Запуск (из корня проекта):
  set AI_PROVIDER=mock
  python -m scripts.smoke_story_service
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Iterator, Callable

from sqlalchemy.orm import Session

from src.config import Config
from src.logging_setup import setup_logging
from src.db.session import get_session_factory
from src.services import StoryService, build_ai_service


@contextmanager
def session_scope(session_factory: Callable[[], Session]) -> Iterator[Session]:
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def main() -> None:
    os.environ.setdefault("AI_PROVIDER", "mock")
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.smoke_story_service")

    SessionFactory = get_session_factory(config)

    with session_scope(SessionFactory) as s:
        svc = StoryService(s)
        # 1) Создаём историю
        story = svc.create_story(
            title="Smoke Story",
            description="Проверка StoryService",
            group_id=None,
        )
        logger.info("Created story id=%s title=%s", story.id, story.title)

        # 2) Обновляем канон через AI (mock)
        ai = build_ai_service(config)
        public_scene = (
            "Герой нашёл карту в старой книге и понял, что она ведёт в подземелье."
        )
        story = svc.update_canon_via_ai(
            story_id=story.id, ai=ai, public_scene_text=public_scene
        )
        logger.info("Canon length=%s", len(story.canon_summary or ""))

        # 3) Прогресс пересчитаем (0, если нет сохранённых шагов AI_CONTINUATION)
        story = svc.recalc_progress(story_id=story.id)
        logger.info("Rounds completed=%s", story.rounds_completed)

        # 4) Завершаем историю
        story = svc.complete_story(story_id=story.id)
        logger.info("Completed story status=%s", story.status)

        logger.info("=== OK: smoke_story_service passed ===")


if __name__ == "__main__":
    main()
