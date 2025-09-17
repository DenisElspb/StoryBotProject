"""Обработчики CallbackQuery для inline‑кнопок.

Поддерживаемые действия (prefix:payload):
- join:<story_id>
- newstory:<group_id>
- skip:<story_id>
"""

from __future__ import annotations

import logging
from typing import Optional

from aiogram import Router, F
from aiogram.types import CallbackQuery
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config


logger = logging.getLogger(__name__)


def _parse_int(value: str) -> Optional[int]:
    try:
        return int(value)
    except Exception:
        return None


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="callbacks-router")

    @router.callback_query(F.data.startswith("join:"))
    async def cb_join(call: CallbackQuery) -> None:
        if not call.data:
            return
        _, sid = call.data.split(":", 1)
        story_id = _parse_int(sid)
        if story_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return
        # Редиректим на команду /join для переиспользования логики
        await call.message.bot.delete_message(
            call.message.chat.id, call.message.message_id
        )
        await call.message.bot.send_message(call.message.chat.id, "/join")

    @router.callback_query(F.data.startswith("newstory:"))
    async def cb_newstory(call: CallbackQuery) -> None:
        if not call.data:
            return
        _, gid = call.data.split(":", 1)
        group_id = _parse_int(gid)
        if group_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return
        # Редирект на /newstory
        await call.message.bot.delete_message(
            call.message.chat.id, call.message.message_id
        )
        await call.message.bot.send_message(call.message.chat.id, "/newstory")

    @router.callback_query(F.data.startswith("skip:"))
    async def cb_skip(call: CallbackQuery) -> None:
        if not call.data:
            return
        _, sid = call.data.split(":", 1)
        story_id = _parse_int(sid)
        if story_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return
        # Редирект на /skip (фильтры проверят права)
        await call.message.bot.send_message(call.message.chat.id, "/skip")
        await call.answer()

    return router
