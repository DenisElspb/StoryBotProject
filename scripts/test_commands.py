#!/usr/bin/env python3
"""Скрипт для тестирования и принудительного обновления команд бота."""

import asyncio
import sys
from pathlib import Path

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeDefault,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllChatAdministrators,
)

# Добавляем корневую папку проекта в путь
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import Config  # noqa: E402


async def test_commands() -> None:
    """Тестирование регистрации команд бота."""
    config = Config()
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    try:
        print("🔄 Регистрация команд...")

        # Команды для приватных чатов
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
        await bot.set_my_commands(private_cmds, scope=BotCommandScopeDefault())
        print(f"✅ Приватные чаты: {len(private_cmds)} команд")

        # Команды для групповых чатов
        group_cmds = [
            BotCommand(command="help", description="Панель управления"),
            BotCommand(command="newstory", description="Создать новую историю"),
            BotCommand(command="join", description="Вступить в историю"),
        ]
        await bot.set_my_commands(group_cmds, scope=BotCommandScopeAllGroupChats())
        print(f"✅ Группы: {len(group_cmds)} команд")

        # Команды для админов групп
        admin_cmds = [
            BotCommand(command="help", description="Панель управления"),
            BotCommand(command="newstory", description="Создать новую историю"),
            BotCommand(command="join", description="Вступить в историю"),
            BotCommand(command="skip", description="Пропустить ход"),
        ]
        await bot.set_my_commands(
            admin_cmds, scope=BotCommandScopeAllChatAdministrators()
        )
        print(f"✅ Админы: {len(admin_cmds)} команд")

        print("\n🎉 Все команды успешно зарегистрированы!")
        print("\n📝 Инструкции:")
        print("1. Добавь бота в новую группу")
        print("2. В группе нажми на имя бота")
        print("3. Выбери 'Commands' или 'Команды'")
        print("4. Должны появиться команды для групп")

    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(test_commands())
