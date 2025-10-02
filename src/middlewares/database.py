"""Database session middleware для автоматического управления сессиями.

Middleware создаёт и закрывает сессию БД для каждого обновления,
добавляя её в контекст handler'а.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.orm import Session, sessionmaker


class DatabaseMiddleware(BaseMiddleware):
    """Middleware для автоматического инжекта сессии БД в handlers.

    Создает сессию перед обработкой апдейта и закрывает после.
    В случае исключения выполняет rollback.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        """Инициализация middleware.

        Args:
            session_factory: Фабрика SQLAlchemy сессий
        """
        super().__init__()
        self._session_factory = session_factory

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Создать сессию, передать в handler и корректно закрыть.

        Args:
            handler: Следующий handler в цепочке
            event: Telegram событие (Message, CallbackQuery и т.д.)
            data: Контекст данных для handler'а

        Returns:
            Результат выполнения handler'а
        """
        session = self._session_factory()
        data["session"] = session

        try:
            result = await handler(event, data)
            # Успешная обработка — коммитим, если handler не сделал это явно
            # (для явных коммитов в handler'ах это будет no-op)
            if session.is_active:
                session.commit()
            return result
        except Exception:
            # При ошибке откатываем транзакцию
            session.rollback()
            raise
        finally:
            # Всегда закрываем сессию
            session.close()
