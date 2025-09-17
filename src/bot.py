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
from handlers.leave import get_router as leave_router
from handlers.mygames import get_router as mygames_router
from handlers.skip import get_router as skip_router
from handlers.message import get_router as message_router
from handlers.join import get_router as join_router
from aiogram.types import (
    BotCommand,
    BotCommandScopeDefault,
    BotCommandScopeAllGroupChats,
)
from sqlalchemy import text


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
        self.dp.include_router(join_router(self.session_factory, self.config))
        # Управление историями (п.5.2)
        self.dp.include_router(story_router(self.session_factory, self.config))
        # Игровые команды (начало п.5.3)
        self.dp.include_router(idea_router(self.session_factory, self.config))
        self.dp.include_router(leave_router(self.session_factory, self.config))
        self.dp.include_router(mygames_router(self.session_factory, self.config))
        self.dp.include_router(skip_router(self.session_factory, self.config))
        self.dp.include_router(message_router(self.session_factory, self.config))

    async def _register_bot_commands(self) -> None:
        """Регистрируем команды для приватных и групповых чатов."""
        private_cmds = [
            BotCommand(command="start", description="Начать"),
            BotCommand(command="help", description="Справка"),
            BotCommand(command="mygames", description="Мои истории"),
            BotCommand(command="queue", description="Очередь"),
            BotCommand(command="progress", description="Прогресс"),
            BotCommand(command="canon", description="Канон"),
            BotCommand(command="story", description="Показать историю"),
            BotCommand(command="idea", description="Отправить идею"),
            BotCommand(command="leave", description="Выйти из истории"),
        ]
        group_cmds = [
            BotCommand(command="help", description="Справка"),
            BotCommand(command="newstory", description="Создать историю"),
            BotCommand(command="join", description="Войти в историю"),
            BotCommand(command="skip", description="Пропустить текущего (админ)"),
        ]
        await self.bot.set_my_commands(private_cmds, scope=BotCommandScopeDefault())
        await self.bot.set_my_commands(group_cmds, scope=BotCommandScopeAllGroupChats())

    async def start(self) -> None:
        """Запуск бота"""
        self.logger.info("Бот запускается...")

        try:
            # Health-check БД: проверим наличие ключевых таблиц
            with self.session_factory() as s:
                s.execute(text("SELECT 1 FROM groups LIMIT 1"))
                s.execute(text("SELECT 1 FROM users LIMIT 1"))
                s.execute(text("SELECT 1 FROM stories LIMIT 1"))
                s.execute(text("SELECT 1 FROM queue_entries LIMIT 1"))
                s.execute(text("SELECT 1 FROM steps LIMIT 1"))
            self.logger.info("DB health-check passed")
            await self._register_bot_commands()
            # Запуск polling
            await self.dp.start_polling(self.bot)
        except Exception as e:
            self.logger.error(f"DB health-check failed or startup error: {e}")
            raise
        finally:
            await self.bot.session.close()

    async def stop(self) -> None:
        """Остановка бота"""
        self.logger.info("Бот останавливается...")
        await self.bot.session.close()
