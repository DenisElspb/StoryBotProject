"""
StoryBot - основной класс Telegram бота
"""

import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from src.config import Config
from sqlalchemy.orm import sessionmaker, Session
from src.db.session import get_session_factory
from handlers.start import get_router as start_router
from handlers.help import get_router as help_router
from handlers.queue import get_router as queue_router
from handlers.progress import get_router as progress_router
from handlers.canon import get_router as canon_router
from handlers.newstory import get_router as newstory_router
from handlers.story import get_router as story_router
from handlers.idea import get_router as idea_router


class StoryBot:
    """Основной класс Telegram бота для создания коллективных историй"""

    def __init__(self, config: Config) -> None:
        """Инициализация бота"""
        self.config = config
        self.bot = Bot(
            token=config.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        self.dp = Dispatcher()
        self.logger = logging.getLogger(__name__)
        self.session_factory: sessionmaker[Session] = get_session_factory(config)

        # Регистрация обработчиков
        self._register_handlers()

    def _register_handlers(self) -> None:
        """Регистрация обработчиков команд"""
        # Базовые команды (п.5.1)
        self.dp.include_router(start_router(self.session_factory, self.config))
        self.dp.include_router(help_router(self.session_factory, self.config))
        self.dp.include_router(queue_router(self.session_factory, self.config))
        self.dp.include_router(progress_router(self.session_factory, self.config))
        self.dp.include_router(canon_router(self.session_factory, self.config))
        self.dp.include_router(newstory_router(self.session_factory, self.config))
        # Управление историями (п.5.2)
        self.dp.include_router(story_router(self.session_factory, self.config))
        # Игровые команды (начало п.5.3)
        self.dp.include_router(idea_router(self.session_factory, self.config))

    async def start(self) -> None:
        """Запуск бота"""
        self.logger.info("Бот запускается...")

        try:
            # Запуск polling
            await self.dp.start_polling(self.bot)
        except Exception as e:
            self.logger.error(f"Ошибка запуска бота: {e}")
            raise
        finally:
            await self.bot.session.close()

    async def stop(self) -> None:
        """Остановка бота"""
        self.logger.info("Бот останавливается...")
        await self.bot.session.close()
