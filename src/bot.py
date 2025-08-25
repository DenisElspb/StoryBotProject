"""
StoryBot - основной класс Telegram бота
"""

import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from src.config import Config


class StoryBot:
    """Основной класс Telegram бота для создания коллективных историй"""

    def __init__(self, config: Config) -> None:
        """Инициализация бота"""
        self.config = config
        self.bot = Bot(token=config.bot_token, parse_mode=ParseMode.HTML)
        self.dp = Dispatcher()
        self.logger = logging.getLogger(__name__)

        # Регистрация обработчиков
        self._register_handlers()

    def _register_handlers(self) -> None:
        """Регистрация обработчиков команд"""
        # TODO: Добавить регистрацию обработчиков
        pass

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
