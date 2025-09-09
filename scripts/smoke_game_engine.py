"""
Smoke‑тест GameEngine (без Telegram).

Запуск (из корня проекта):
  python -m scripts.smoke_game_engine

Сценарий:
- Создать историю и очередь из одного пользователя.
- Прокрутить один ход через GameEngine: идея → генерация → публикация.
"""

from __future__ import annotations

import logging
from datetime import datetime
import random

from sqlalchemy.orm import Session

from src.config import Config
from src.db.session import get_session_factory
from src.logging_setup import setup_logging
from src.models.enums import StepType
from src.models.story import Story
from src.models.step import Step
from src.models.user import User
from src.services import StoryService, QueueService
from src.services.ai.factory import build_ai_service
from src.services.game_engine import GameEngine, TurnContext


def create_user(session: Session, username: str = "smoke_user") -> User:
    # Генерируем уникальный telegram_id для избежания конфликтов уникальности
    tg_id = 10**12 + random.randint(0, 10**6)
    user = User(
        telegram_id=tg_id, username=username, first_name="Smoke", last_name="Test"
    )
    session.add(user)
    session.flush()
    return user


def create_story_with_queue(session: Session, title: str, user_id: int) -> int:
    stories = StoryService(session)
    queue = QueueService(session)
    story = stories.create_story(title=title, description=None, group_id=None)
    queue.add_user_to_story_queue(story_id=story.id, user_id=user_id)
    session.flush()
    return int(story.id)


def main() -> None:
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.smoke_game_engine")

    session_factory = get_session_factory(config)
    with session_factory() as session:
        # Предусловия
        user = create_user(session)
        story_id = create_story_with_queue(
            session, title="Smoke Story", user_id=user.id
        )

        # Сервисы
        ai = build_ai_service(config)
        engine = GameEngine(session=session, config=config)

        # Контекст хода
        ctx = TurnContext(
            story_id=story_id,
            current_user_id=user.id,
            genre_name="fantasy",
            progress_stage="развитие",
            turn_started_at=datetime.utcnow(),
        )

        published: dict[str, str] = {}
        notifications: list[tuple[int, str]] = []

        def publish_public_text(
            st_id: int, public_text: str, author_user_id: int
        ) -> None:
            published["text"] = public_text
            logger.info(
                "PUBLISHED: story=%s author=%s\n%s", st_id, author_user_id, public_text
            )

        def notify_user(uid: int, message: str) -> None:
            notifications.append((uid, message))
            logger.info("NOTIFY: %s -> %s", uid, message)

        # Выполнение хода
        engine.process_turn(
            ctx=ctx,
            idea_text="Герой находит древний ключ у подножия горы.",
            ai=ai,
            publish_public_text=publish_public_text,
            notify_user=notify_user,
        )

        # Проверки результата
        steps = (
            session.query(Step)
            .filter(Step.story_id == story_id)
            .order_by(Step.order_index)
            .all()
        )
        assert any(
            s.step_type == StepType.USER_IDEA_PRIVATE for s in steps
        ), "Не сохранён шаг с идеей"
        assert any(
            s.step_type == StepType.AI_CONTINUATION and s.public_text for s in steps
        ), "Не сохранён публичный шаг ИИ"
        story = session.get(Story, story_id)
        assert story and (story.canon_summary or "").strip(), "Канон не обновлён"
        assert "text" in published, "Публикация не выполнена"

        assert notifications, "Уведомления не отправлены"
        logger.info(
            "Smoke GameEngine OK: %d шагов, канон %d симв., уведомлений: %d",
            len(steps),
            len(story.canon_summary or ""),
            len(notifications),
        )


if __name__ == "__main__":
    main()
