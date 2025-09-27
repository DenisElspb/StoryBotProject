#!/usr/bin/env python3
"""Скрипт для принудительного обновления команд бота с разными scope."""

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
    BotCommandScopeAllPrivateChats,
)

# Добавляем корневую папку проекта в путь
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import Config  # noqa: E402


async def force_update_commands() -> None:
    """Принудительное обновление команд бота."""
    config = Config()
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    try:
        print("🔄 Принудительное обновление команд...")

        # Команды для всех приватных чатов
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

        # Команды для всех групповых чатов
        group_cmds = [
            BotCommand(command="help", description="Панель управления"),
            BotCommand(command="newstory", description="Создать новую историю"),
            BotCommand(command="join", description="Вступить в историю"),
        ]

        # Команды для админов групп
        admin_cmds = [
            BotCommand(command="help", description="Панель управления"),
            BotCommand(command="newstory", description="Создать новую историю"),
            BotCommand(command="join", description="Вступить в историю"),
            BotCommand(command="skip", description="Пропустить ход"),
        ]

        # Регистрируем команды для разных scope
        scopes = [
            ("Приватные чаты (по умолчанию)", private_cmds, BotCommandScopeDefault()),
            ("Все приватные чаты", private_cmds, BotCommandScopeAllPrivateChats()),
            ("Все группы", group_cmds, BotCommandScopeAllGroupChats()),
            ("Админы групп", admin_cmds, BotCommandScopeAllChatAdministrators()),
        ]

        for scope_name, commands, scope in scopes:
            try:
                await bot.set_my_commands(commands, scope=scope)
                print(f"✅ {scope_name}: {len(commands)} команд")
            except Exception as e:
                print(f"❌ {scope_name}: {e}")

        print("\n🎉 Команды обновлены!")
        print("\n📱 Попробуй сейчас:")
        print("1. В группе: /help")
        print("2. В группе: /newstory")
        print("3. В группе: /join")
        print("4. Если не работает - проверь, что бот админ группы")

    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(force_update_commands())
