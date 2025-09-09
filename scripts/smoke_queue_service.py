"""
Smoke‑тест QueueService без Telegram.

Запуск (из корня проекта):
  python -m scripts.smoke_queue_service | cat
"""

from __future__ import annotations

import logging
import os
import random
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.models import User, Group, Story
from src.models.enums import StoryStatus
from src.services.queue_service import QueueService


@contextmanager
def session_scope() -> Iterator[Session]:
    db_url = os.getenv("DATABASE_URL", "sqlite:///data/storybot.db")
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, future=True, connect_args=connect_args)
    SessionFactory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = SessionFactory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    logger = logging.getLogger("scripts.smoke_queue_service")

    with session_scope() as s:
        # Изолированные данные для предотвращения конфликтов с уникальными индексами
        group = Group(
            telegram_id=random.randrange(10_000_000, 99_999_999), title="Smoke Q Group"
        )
        s.add(group)
        s.flush()

        story = Story(
            title=f"Smoke Q Story {random.randrange(1000, 9999)}",
            description="Smoke test for QueueService",
            status=StoryStatus.ACTIVE,
            group_id=group.id,
            rounds_completed=0,
        )
        s.add(story)
        s.flush()

        alice = User(
            telegram_id=random.randrange(1_000_000_000_000, 9_999_999_999_999),
            username=f"alice_q_{random.randrange(1000, 9999)}",
        )
        bob = User(
            telegram_id=random.randrange(1_000_000_000_000, 9_999_999_999_999),
            username=f"bob_q_{random.randrange(1000, 9999)}",
        )
        s.add_all([alice, bob])
        s.flush()

        q = QueueService(s)

        # Добавление в очередь
        e1 = q.add_user_to_story_queue(story_id=story.id, user_id=alice.id)
        e2 = q.add_user_to_story_queue(story_id=story.id, user_id=bob.id)
        s.flush()
        assert (
            e1.position == 1 and e2.position == 2
        ), "Неверные позиции после добавления"
        logger.info("Add OK: positions -> alice=%s, bob=%s", e1.position, e2.position)

        # Текущий игрок
        cur = q.get_current_player(story_id=story.id)
        assert cur and cur.user_id == alice.id, "Текущий игрок должен быть Alice"
        logger.info("Current OK: user_id=%s (alice)", cur.user_id)

        # Таймаут и ротация (симулируем 9 часов назад при лимите 8 часов)
        turn_started_at = datetime.now(timezone.utc) - timedelta(hours=9)
        rotated = q.rotate_on_timeout(
            story_id=story.id,
            current_user_id=alice.id,
            turn_started_at=turn_started_at,
            timeout_hours=8,
        )
        s.flush()
        assert rotated is not None, "Должна произойти ротация по таймауту"
        logger.info("Timeout rotate OK: moved user_id=%s to end", rotated.user_id)

        # Теперь первым должен быть Bob
        cur2 = q.get_current_player(story_id=story.id)
        assert cur2 and cur2.user_id == bob.id, "После ротации первым должен быть Bob"
        logger.info("Post-rotate current OK: user_id=%s (bob)", cur2.user_id)

        # Доведём пропуски Alice до автоисключения (без ротации на 3-м)
        q.register_skip(story_id=story.id, user_id=alice.id)  # 2
        cnt = q.register_skip(story_id=story.id, user_id=alice.id)  # 3 -> автоудаление
        s.flush()
        assert cnt >= 3, "Счётчик пропусков должен быть >= 3"
        queue_users = [e.user_id for e in q.list_story_queue(story_id=story.id)]
        assert (
            alice.id not in queue_users
        ), "Alice должна быть исключена после 3 пропусков"
        logger.info("Auto-exclude OK: alice removed after 3 skips")

        # Удалим Bob из очереди и проверим, что очередь пуста
        removed = q.remove_user_from_story_queue(story_id=story.id, user_id=bob.id)
        s.flush()
        assert removed, "Bob должен удалиться"
        assert (
            len(q.list_story_queue(story_id=story.id)) == 0
        ), "Очередь должна быть пустой"
        logger.info("Remove OK: queue is empty")

        logger.info("=== OK: smoke_queue_service passed ===")


if __name__ == "__main__":
    main()
