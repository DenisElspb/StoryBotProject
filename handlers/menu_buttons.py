"""Обработчики текстовых кнопок Reply-клавиатуры (личные чаты).

Кнопки: Идея, Очередь, Прогресс, Канон, Мои истории, Выйти из истории.
"""

from __future__ import annotations

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.queue import QueueEntry
from src.models.user import User
from src.services.keyboards import kb_private_main_menu
from handlers.help import get_router as help_router  # noqa: F401
from src.services.messages import M
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.services.utils import find_active_story_by_user, progress_stage_from_rounds


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для текстовых кнопок меню в личке."""

    router = Router(name="menu-buttons-router")

    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "идея")
    async def btn_idea(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await message.answer(
                    M.NO_ACTIVE_STORY, reply_markup=kb_private_main_menu()
                )
                return
            q = QueueService(session)
            head = q.get_current_player(story.id)
            if head is None or head.user_id != user.id:
                await message.answer(
                    M.NOT_YOUR_TURN, reply_markup=kb_private_main_menu()
                )
                return
            await message.answer(
                M.SEND_IDEA_PROMPT, reply_markup=kb_private_main_menu()
            )
        finally:
            session.close()

    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "очередь")
    async def btn_queue(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await message.answer(
                    M.NO_ACTIVE_STORY, reply_markup=kb_private_main_menu()
                )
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
            await message.answer("\n".join(lines), reply_markup=kb_private_main_menu())
        finally:
            session.close()

    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "прогресс")
    async def btn_progress(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(
                    M.NO_ACTIVE_STORY, reply_markup=kb_private_main_menu()
                )
                return
            s = StoryService(session)
            story = s.get_by_id(entry.story_id)
            stage = progress_stage_from_rounds(
                story.rounds_completed, max_rounds=config.max_rounds_per_story
            )
            await message.answer(
                f"Прогресс: {stage}", reply_markup=kb_private_main_menu()
            )
        finally:
            session.close()

    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "канон")
    async def btn_canon(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(
                    M.NO_ACTIVE_STORY, reply_markup=kb_private_main_menu()
                )
                return
            s = StoryService(session)
            canon = s.get_canon_text(entry.story_id)
            if not canon:
                await message.answer(
                    "Канон пока пуст. Сыграйте первый раунд.",
                    reply_markup=kb_private_main_menu(),
                )
            else:
                await message.answer(canon, reply_markup=kb_private_main_menu())
        finally:
            session.close()

    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "мои истории")
    async def btn_mygames(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(
                    M.NO_ACTIVE_STORY, reply_markup=kb_private_main_menu()
                )
                return
            s = StoryService(session)
            story = s.get_by_id(entry.story_id)
            await message.answer(
                (
                    f"Ваша активная история\n"
                    f"- Название: <b>{story.title}</b> (id={story.id})\n"
                    f"Команды: /queue, /progress, /canon, /leave"
                ),
                reply_markup=kb_private_main_menu(),
            )
        finally:
            session.close()

    @router.message(
        F.chat.type == ChatType.PRIVATE, F.text.casefold() == "выйти из истории"
    )
    async def btn_leave(message: Message) -> None:
        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer(M.START_FIRST, reply_markup=kb_private_main_menu())
                return
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(
                    "У вас нет активных историй.", reply_markup=kb_private_main_menu()
                )
                return
            q = QueueService(session)
            removed = q.remove_user_from_story_queue(
                story_id=entry.story_id, user_id=user.id
            )
            session.flush()
            session.commit()
            if removed:
                await message.answer(
                    "Вы вышли из текущей истории.", reply_markup=kb_private_main_menu()
                )
            else:
                await message.answer(
                    "Не удалось выйти из истории. Попробуйте позже.",
                    reply_markup=kb_private_main_menu(),
                )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # Справка (кнопка Reply)
    @router.message(F.chat.type == ChatType.PRIVATE, F.text.casefold() == "справка")
    async def btn_help(message: Message) -> None:
        text = (
            "Справка (личный чат):\n\n"
            "Доступные команды:\n"
            "- /start — регистрация\n"
            "- /mygames — моя активная история\n"
            "- /queue — очередь игроков\n"
            "- /progress — стадия прогресса\n"
            "- /canon — краткий канон\n"
            "- /story — показать текущую историю\n"
            "- /idea — отправьте идею текстом\n"
            "- /leave — выйти из истории\n"
            "- /help — эта справка\n"
        )
        await message.answer(text, reply_markup=kb_private_main_menu())

    return router
