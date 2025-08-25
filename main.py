#!/usr/bin/env python3
"""
StoryBot - Telegram бот для создания коллективных историй с ИИ
Основной файл запуска приложения
"""

import asyncio
import logging
from src.bot import StoryBot
from src.config import Config

async def main():
    """Основная функция запуска бота"""
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    
    try:
        # Инициализация конфигурации
        config = Config()
        
        # Создание и запуск бота
        bot = StoryBot(config)
        logger.info("Запуск StoryBot...")
        
        await bot.start()
        
    except Exception as e:
        logger.error(f"Ошибка запуска бота: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(main())
