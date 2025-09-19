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
from src.models.user import User
from src.models.queue import QueueEntry
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.services.utils import find_active_story_by_user, progress_stage_from_rounds
from src.services.messages import M
from src.models.enums import StepType
from src.models.step import Step
from sqlalchemy import select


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

    # Главное меню (личка)
    @router.callback_query(F.data == "menu:idea")
    async def menu_idea(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer(M.START_FIRST)
                await call.answer()
                return

            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await call.message.answer(M.NO_ACTIVE_STORY)
                await call.answer()
                return

            q = QueueService(session)
            head = q.get_current_player(story.id)
            if head is None or head.user_id != user.id:
                await call.message.answer(M.NOT_YOUR_TURN)
                await call.answer()
                return

            await call.message.answer(M.SEND_IDEA_PROMPT)
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:queue")
    async def menu_queue(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer(M.START_FIRST)
                await call.answer()
                return
            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await call.message.answer(M.NO_ACTIVE_STORY)
                await call.answer()
                return
            q = QueueService(session)
            entries = q.list_story_queue(story.id)
            head_entry = q.get_current_player(story.id)
            lines = ["Текущая очередь:"]
            for entry in entries:
                is_head = head_entry is not None and entry.id == head_entry.id
                marker = "👉 " if is_head else ""
                uname = entry.user.username or f"id{entry.user.telegram_id}"
                lines.append(f"{marker}{entry.position}. @{uname}")
            await call.message.answer("\n".join(lines))
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:progress")
    async def menu_progress(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer(M.START_FIRST)
                await call.answer()
                return
            # Найдём любую активную запись участия
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await call.message.answer(M.NO_ACTIVE_STORY)
                await call.answer()
                return
            s = StoryService(session)
            story = s.get_by_id(entry.story_id)
            stage = progress_stage_from_rounds(story.rounds_completed)
            await call.message.answer(f"Прогресс: {stage}")
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:canon")
    async def menu_canon(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer(M.START_FIRST)
                await call.answer()
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await call.message.answer(M.NO_ACTIVE_STORY)
                await call.answer()
                return
            s = StoryService(session)
            canon = s.get_canon_text(entry.story_id)
            if not canon:
                await call.message.answer("Канон пока пуст. Сыграйте первый раунд.")
            else:
                await call.message.answer(canon)
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:mygames")
    async def menu_mygames(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer(M.START_FIRST)
                await call.answer()
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await call.message.answer(M.NO_ACTIVE_STORY)
                await call.answer()
                return
            s = StoryService(session)
            story = s.get_by_id(entry.story_id)
            await call.message.answer(
                (
                    f"Ваша активная история\n"
                    f"- Название: <b>{story.title}</b> (id={story.id})\n"
                    f"Команды: /queue, /progress, /canon, /leave"
                )
            )
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:leave")
    async def menu_leave(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await call.message.answer("Сначала используйте /start.")
                await call.answer()
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await call.message.answer("У вас нет активных историй.")
                await call.answer()
                return
            q = QueueService(session)
            removed = q.remove_user_from_story_queue(
                story_id=entry.story_id, user_id=user.id
            )
            session.flush()
            session.commit()
            if removed:
                await call.message.answer("Вы вышли из текущей истории.")
            else:
                await call.message.answer(
                    "Не удалось выйти из истории. Попробуйте позже."
                )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data == "menu:story")
    async def menu_story(call: CallbackQuery) -> None:
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer()
                return
            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await call.message.answer(M.ACTIVE_STORY_NOT_FOUND)
                await call.answer()
                return
            steps_stmt = (
                select(Step)
                .where(Step.story_id == story.id)
                .where(Step.step_type == StepType.AI_CONTINUATION)
                .order_by(Step.order_index.asc(), Step.id.asc())
            )
            steps = list(session.scalars(steps_stmt).all())
            if not steps:
                await call.message.answer(M.story_no_public_scenes(story.title))
                await call.answer()
                return
            # Собрать текст как в /story
            parts: list[str] = []
            total = 0
            max_chars = 3500
            truncated = False
            for step in steps:
                chunk = (step.public_text or "").strip()
                if not chunk:
                    continue
                add_len = len(chunk) + (2 if parts else 0)
                if total + add_len > max_chars:
                    remaining = max(0, max_chars - total - (2 if parts else 0))
                    if remaining > 0:
                        parts.append(("\n\n" if parts else "") + chunk[:remaining])
                    truncated = True
                    break
                parts.append(("\n\n" if parts else "") + chunk)
                total += add_len
            suffix = M.TRUNCATED_SUFFIX if truncated else ""
            header = M.story_header(story.title)
            await call.message.answer(header + "".join(parts).strip() + suffix)
        finally:
            session.close()
        await call.answer()

    return router
