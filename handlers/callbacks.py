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
from aiogram.enums import ChatMemberStatus
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.user import User
from src.models.queue import QueueEntry
from src.services.queue_service import QueueService, QueueConstraintError
from src.services.story_service import StoryService
from src.services.utils import (
    find_active_story_by_user,
    find_active_story_by_group,
    progress_stage_from_rounds,
)
from src.services.messages import M
from src.models.enums import StepType
from src.models.step import Step
from sqlalchemy import select, func
from src.services.genre_service import GenreManager
from src.services.keyboards import kb_group_system, kb_group_genres
from src.models.group import Group

# from src.services.group_service import GroupService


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
        # Прямое добавление пользователя в очередь, чтобы работать в read-only группах
        session = session_factory()
        try:
            tg = call.from_user
            if tg is None:
                await call.answer("Нет данных пользователя", show_alert=True)
                return

            # Найти/создать пользователя
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                user = User(
                    telegram_id=tg.id,
                    username=tg.username,
                    first_name=tg.first_name,
                    last_name=tg.last_name,
                )
                session.add(user)
                session.flush()

            # Проверка: не состоит ли уже в этой истории
            exists_stmt = select(QueueEntry.id).where(
                (QueueEntry.story_id == story_id) & (QueueEntry.user_id == user.id)
            )
            exists = session.execute(exists_stmt).scalar_one_or_none() is not None
            if exists:
                await call.message.answer(M.ALREADY_IN_STORY)
                await call.answer()
                return

            # Лимит размера очереди (используем такой же подход, как в /join)
            count_stmt = select(func.count(QueueEntry.id)).where(
                QueueEntry.story_id == story_id
            )
            current_count = int(session.execute(count_stmt).scalar_one() or 0)
            limit = config.max_queue_size
            if current_count >= limit:
                await call.message.answer(M.QUEUE_LIMIT_REACHED)
                await call.answer()
                return

            # Добавление
            q = QueueService(session)
            try:
                q.add_user_to_story_queue(story_id=story_id, user_id=user.id)
                session.flush()
            except QueueConstraintError as exc:
                await call.message.answer(str(exc))
                await call.answer()
                return

            session.commit()
            await call.message.answer(M.ADDED_TO_QUEUE)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data.startswith("newstory:"))
    async def cb_newstory(call: CallbackQuery) -> None:
        if not call.data:
            return
        _, gid = call.data.split(":", 1)
        group_id = _parse_int(gid)
        if group_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return

        # Проверка прав: только админ чата может создавать новую историю
        try:
            member = await call.message.bot.get_chat_member(
                call.message.chat.id, call.from_user.id  # type: ignore[arg-type]
            )
            status = getattr(member, "status", None)
            if status not in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}:
                await call.answer("Только для админов группы", show_alert=True)
                return
        except Exception:
            await call.answer("Не удалось проверить права", show_alert=True)
            return

        session = session_factory()
        try:
            # 1) Зафиксировать/создать запись группы
            tg_group_id = int(call.message.chat.id)
            tg_group_title = (call.message.chat.title or "Группа").strip()
            group = (
                session.query(Group).filter(Group.telegram_id == tg_group_id).first()
            )
            if group is None:
                group = Group(telegram_id=tg_group_id, title=tg_group_title)
                session.add(group)
                session.flush()

            # 2) Проверка: в группе уже есть активная история?
            from src.services.utils import find_active_story_by_group

            existing = find_active_story_by_group(session, tg_group_id)
            if existing is not None:
                await call.answer("Уже есть активная история", show_alert=True)
                return

            # 3) Показать выбор жанров (без создания истории на этом шаге)
            gm = GenreManager()
            genres = gm.list()

            # Пытаемся отредактировать исходное сообщение панели
            try:
                await call.message.edit_text(
                    "Выберите жанр новой истории:",
                    reply_markup=kb_group_genres(group_id=tg_group_id, genres=genres),
                )
            except Exception:
                # Если редактирование невозможно — отправим новое сообщение
                await call.message.answer(
                    "Выберите жанр новой истории:",
                    reply_markup=kb_group_genres(group_id=tg_group_id, genres=genres),
                )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data.startswith("skip:"))
    async def cb_skip(call: CallbackQuery) -> None:
        if not call.data:
            return
        _, sid = call.data.split(":", 1)
        story_id = _parse_int(sid)
        if story_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return
        # Проверка прав: только админ
        try:
            member = await call.message.bot.get_chat_member(
                call.message.chat.id, call.from_user.id  # type: ignore[arg-type]
            )
            status = getattr(member, "status", None)
            if status not in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}:
                await call.answer("Только для админов", show_alert=True)
                return
        except Exception:
            await call.answer("Не удалось проверить права", show_alert=True)
            return

        session = session_factory()
        try:
            from src.services.utils import find_active_story_with_queue_by_group

            # локальный импорт не используется — удалён

            tg_group_id = int(call.message.chat.id)
            story = find_active_story_with_queue_by_group(session, tg_group_id)
            if story is None:
                await call.message.answer(M.ACTIVE_STORY_NOT_FOUND)
                await call.answer()
                return

            q = QueueService(session)
            s = StoryService(session)
            entries = q.list_story_queue(story.id)
            if not entries:
                await call.message.answer(M.ACTIVE_STORY_NOT_FOUND)
                await call.answer()
                return
            if len(entries) == 1:
                await call.message.answer(M.SKIP_NOT_ALLOWED_SINGLE)
                await call.answer()
                return

            head = entries[0]
            q.register_skip(story_id=story.id, user_id=head.user_id)
            q.move_first_to_end(story.id)
            s.recalc_progress(story.id)
            session.flush()
            session.commit()
            await call.message.answer("Текущий игрок пропущен. Очередь обновлена.")
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        await call.answer()

    @router.callback_query(F.data.startswith("genre:"))
    async def cb_genre(call: CallbackQuery) -> None:
        """Выбор жанра в группе: создаёт историю и показывает кнопку «Вступить».

        Формат данных: genre:<group_id>:<genre_name>
        """
        if not call.data:
            return
        parts = call.data.split(":", 2)
        if len(parts) != 3:
            await call.answer("Ошибка данных", show_alert=True)
            return
        _, gid, genre_name = parts
        group_id = _parse_int(gid)
        if group_id is None:
            await call.answer("Ошибка данных", show_alert=True)
            return

        session = session_factory()
        try:
            # Валидация жанра
            gm = GenreManager()
            if gm.try_get(genre_name) is None:
                await call.answer("Неизвестный жанр", show_alert=True)
                return

            # Группа - создать, если не найдена
            group = session.query(Group).filter(Group.telegram_id == group_id).first()
            if group is None:
                # Получаем информацию о группе из чата
                try:
                    chat_info = await call.bot.get_chat(group_id)
                    group_title = chat_info.title or "Группа"
                except Exception:
                    group_title = "Группа"

                group = Group(telegram_id=group_id, title=group_title)
                session.add(group)
                session.flush()

            # Повторное создание истории недопустимо
            # На практике проверим активную историю утилитой

            if find_active_story_by_group(session, group_id) is not None:
                await call.answer("Уже есть активная история", show_alert=True)
                return

            # Проверка MVP: пользователь уже участвует в активной истории?
            tg_user = call.from_user
            if tg_user is not None:
                user_active_story = find_active_story_by_user(session, tg_user.id)
                if user_active_story is not None:
                    await call.answer(
                        (
                            "❌ В MVP вы можете участвовать только в одной истории одновременно.\n"
                            "Сначала завершите текущую историю или выйдите из неё."
                        ),
                        show_alert=True,
                    )
                    return

            # Заголовок
            genre_ru = gm.get(genre_name).display_name_ru()
            default_title = f"История группы «{group.title}» — {genre_ru}"

            s = StoryService(session)
            story = s.create_story(
                title=default_title, description=None, group_id=group.id
            )

            # Автодобавление инициатора в очередь (если есть человек)
            tg = call.from_user
            if tg is not None:
                user = session.query(User).filter(User.telegram_id == tg.id).first()
                if user is None:
                    user = User(
                        telegram_id=tg.id,
                        username=tg.username,
                        first_name=tg.first_name,
                        last_name=tg.last_name,
                    )
                    session.add(user)
                    session.flush()
                q = QueueService(session)
                try:
                    q.add_user_to_story_queue(story_id=story.id, user_id=user.id)
                except QueueConstraintError:
                    pass

            session.commit()

            # Информация о жанре и дальнейшие инструкции
            # Оценка примерного объёма всей истории: (мин–макс слов сцены) * (мин–макс раундов)
            scene_range = gm.scene_length_word_range(gm.get(genre_name).scene_length)
            scene_min = scene_range.get("min", 300)
            scene_max = scene_range.get("max", 500)
            rounds_min = getattr(config, "min_rounds_per_story", 7)
            rounds_max = getattr(config, "max_rounds_per_story", 10)
            total_min = scene_min * rounds_min
            total_max = scene_max * rounds_max
            # genre_ru уже вычислен выше

            text = (
                f"✅ Создана новая история группы «{group.title}»\n"
                f"Жанр: <b>{genre_ru}</b> (id={story.id})\n"
                f"Примерный объём всей истории: {total_min}-{total_max} слов.\n"
                f"К истории могут присоединиться до {config.max_queue_size} человек.\n"
                f"Эта группа используется для публикации истории.\n"
                "Все взаимодействие — в личке с ботом @MythMaker_Bot."
            )

            # Определим, можно ли ещё вступать (очередь < лимита)
            from sqlalchemy import select, func
            from src.models.queue import QueueEntry

            count_stmt = select(func.count(QueueEntry.id)).where(
                QueueEntry.story_id == story.id
            )
            current_count = int(session.execute(count_stmt).scalar_one() or 0)
            join_enabled = current_count < int(config.max_queue_size)

            # Скрыть Reply‑клавиатуру на исходном сообщении и показать системную панель
            try:
                await call.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass

            await call.message.edit_text(
                text,
                reply_markup=kb_group_system(
                    group_id=group_id,
                    story_id=story.id,
                    is_admin=True,
                    join_enabled=join_enabled,
                ),
            )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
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
