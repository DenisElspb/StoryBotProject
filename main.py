#!/usr/bin/env python3
"""
StoryBot - Telegram бот для создания коллективных историй с ИИ
Основной файл запуска приложения
"""

import asyncio
import logging
from src.bot import StoryBot
from src.config import Config
from src.logging_setup import setup_logging


async def main() -> None:
    """Основная функция запуска бота"""
    # Настройка логирования через централизованный модуль
    logger = logging.getLogger(__name__)

    try:
        # Инициализация конфигурации
        config = Config()

        # Настройка логирования с учетом конфигурации
        setup_logging(config)

        # Создание и запуск бота
        bot = StoryBot(config)
        logger.info("Запуск StoryBot...")

        await bot.start()

    except Exception as e:
        logger.error(f"Ошибка запуска бота: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
