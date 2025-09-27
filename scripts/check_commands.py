#!/usr/bin/env python3
"""Скрипт для проверки зарегистрированных команд бота."""

import asyncio

# noqa: D104
import sys
from pathlib import Path

# Добавляем корневую папку проекта в путь
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeDefault,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllChatAdministrators,
)
from src.config import Config


async def check_commands() -> None:
    """Проверка зарегистрированных команд бота."""
    config = Config()
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    try:
        print("🔍 Проверка зарегистрированных команд...")

        # Проверяем команды для разных типов чатов
        scopes = [
            ("Приватные чаты", BotCommandScopeDefault()),
            ("Группы", BotCommandScopeAllGroupChats()),
            ("Админы групп", BotCommandScopeAllChatAdministrators()),
        ]

        for scope_name, scope in scopes:
            try:
                commands = await bot.get_my_commands(scope=scope)
                print(f"\n📋 {scope_name}:")
                if commands:
                    for cmd in commands:
                        print(f"  • /{cmd.command} - {cmd.description}")
                else:
                    print("  (нет команд)")
            except Exception as e:
                print(f"  ❌ Ошибка получения команд: {e}")

        print("\n" + "=" * 50)
        print("📝 Инструкции для тестирования:")
        print("1. Убедись, что бот добавлен в группу как АДМИН")
        print("2. Попробуй команды вручную: /help, /newstory, /join")
        print("3. Если команды не работают - проверь права бота")
        print("4. В некоторых клиентах панель команд может не отображаться")

    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(check_commands())
