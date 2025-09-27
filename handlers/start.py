"""Хендлер команды /start.

Реализует приветствие и краткое описание функционала бота.
"""

from __future__ import annotations

from typing import Optional, cast

from aiogram import Router
from aiogram.filters import Command
from aiogram.enums import ChatType
from aiogram.types import Message, User as TgUser
from aiogram import F
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.user import User
from src.services.keyboards import kb_private_main_menu


def _get_or_create_user(session: Session, tg: TgUser) -> User:
    """Найти или создать пользователя по Telegram ID.

    Обновляет username/first_name/last_name при наличии.
    """

    user = cast(
        Optional[User], session.query(User).filter(User.telegram_id == tg.id).first()
    )
    if user is None:
        user = User(
            telegram_id=tg.id,
            username=tg.username,
            first_name=tg.first_name,
            last_name=tg.last_name,
        )
        session.add(user)
        session.flush()
    else:
        # мягкое обновление профиля
        user.username = tg.username
        user.first_name = tg.first_name
        user.last_name = tg.last_name
        session.flush()
    return user


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для команды /start.

    Args:
        session_factory: фабрика SQLAlchemy сессий
        config: конфигурация бота (резерв на будущее)
    """

    router = Router(name="start-router")

    @router.message(Command("start"))
    async def cmd_start(message: Message) -> None:  # noqa: D401
        """Обработчик /start."""

        session = session_factory()
        try:
            # Защищаемся от None на случай нестандартных апдейтов
            tg = message.from_user
            if tg is None:
                return
            _get_or_create_user(session, tg)
            session.flush()
            session.commit()
        finally:
            session.close()

        text = "Привет! Я StoryBot — создаём коллективные истории с ИИ."
        # В группах не показываем Reply‑клавиатуру
        if message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.answer(text)
        else:
            await message.answer(text, reply_markup=kb_private_main_menu())

    # Кнопка «Старт» из ReplyKeyboard -> показать главное меню
    @router.message(F.chat.type == "private", F.text == "Старт")
    async def on_private_start_button(message: Message) -> None:
        await message.answer("Главное меню:", reply_markup=kb_private_main_menu())

    return router
