"""Seed-скрипт для наполнения БД тестовыми данными (разработка)."""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from typing import Iterator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# Добавляем корень проекта в sys.path, чтобы работал импорт src/*
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.models import User, Group, Story, Step, QueueEntry  # noqa: E402
from src.models.enums import StoryStatus, StepType  # noqa: E402


db_url = os.getenv("DATABASE_URL", "sqlite:///data/storybot.db")
connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
engine = create_engine(db_url, future=True, connect_args=connect_args)
SessionFactory = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
)


@contextmanager
def session_scope() -> Iterator[Session]:
    session = SessionFactory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def run() -> None:
    with session_scope() as s:
        # Группа
        group = Group(telegram_id=0, title="Dev Group")
        s.add(group)
        s.flush()

        # Пользователи
        alice = User(telegram_id=1001, username="alice")
        bob = User(telegram_id=1002, username="bob")
        s.add_all([alice, bob])
        s.flush()

        # История
        story = Story(
            title="Test Story",
            description="Тестовая история для разработки",
            status=StoryStatus.ACTIVE,
            group_id=group.id,
            rounds_completed=0,
        )
        s.add(story)
        s.flush()

        # Очередь
        s.add_all(
            [
                QueueEntry(story_id=story.id, user_id=alice.id, position=1),
                QueueEntry(story_id=story.id, user_id=bob.id, position=2),
            ]
        )

        # Шаги: приватная идея + публичное продолжение
        idea = Step(
            story_id=story.id,
            order_index=1,
            step_type=StepType.USER_IDEA_PRIVATE,
            user_idea_private="Герой застрял в лифте между этажами...",
            author_user_id=alice.id,
        )
        cont = Step(
            story_id=story.id,
            order_index=2,
            step_type=StepType.AI_CONTINUATION,
            public_text="Лифт дёрнулся, огни моргнули, и он понял — это лишь начало.",
        )
        s.add_all([idea, cont])


if __name__ == "__main__":
    run()
