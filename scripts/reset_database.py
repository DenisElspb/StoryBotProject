#!/usr/bin/env python3
"""Скрипт для полной очистки базы данных StoryBot."""

import sys
from pathlib import Path

from sqlalchemy import text

# Добавляем корневую папку проекта в путь
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import Config  # noqa: E402
from src.db.session import get_session_factory  # noqa: E402


def reset_database() -> None:
    """Полная очистка базы данных."""
    config = Config()
    session_factory = get_session_factory(config)

    with session_factory() as session:
        try:
            print("🗑️ Очистка базы данных...")

            # Очищаем все таблицы в правильном порядке (учитывая внешние ключи)
            tables_to_clear = [
                "steps",  # Зависит от stories
                "queue_entries",  # Зависит от stories и users
                "stories",  # Зависит от groups
                "groups",  # Независимая
                "users",  # Независимая
            ]

            for table in tables_to_clear:
                result = session.execute(text(f"DELETE FROM {table}"))
                count = result.rowcount
                print(f"  ✅ {table}: удалено {count} записей")

            # Сбрасываем автоинкремент для всех таблиц (если таблицы существуют)
            print("🔄 Сброс автоинкремента...")
            try:
                session.execute(text("DELETE FROM alembic_version"))
            except Exception:
                pass  # Таблица может не существовать

            try:
                session.execute(text("DELETE FROM sqlite_sequence"))
            except Exception:
                pass  # Таблица может не существовать

            session.commit()
            print("✅ База данных полностью очищена!")

        except Exception as e:
            session.rollback()
            print(f"❌ Ошибка очистки базы данных: {e}")
            raise


if __name__ == "__main__":
    reset_database()
