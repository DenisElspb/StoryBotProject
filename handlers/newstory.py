"""Хендлер команды /newstory.

Только для группового чата. В личке отвечает: "Команда для группового чата".
В описании уточняется, что только для администратора группы
(логика прав — в будущем).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.group import Group
from src.services.story_service import StoryService
from src.models.user import User
from src.services.queue_service import QueueService, QueueConstraintError
from src.services.utils import find_active_story_by_group
from src.services.messages import M
from src.services.keyboards import kb_group_system


def _extract_title_from_text(full_text: str | None) -> str | None:
    """Извлечь заголовок из текста команды `/newstory <title>`.

    Возвращает None, если заголовка нет.
    """
    if not full_text:
        return None
    parts = full_text.strip().split(maxsplit=1)
    if len(parts) < 2:
        return None
    title = parts[1].strip()
    return title or None


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    router = Router(name="newstory-router")

    @router.message(Command("newstory"))
    async def cmd_newstory(message: Message) -> None:  # noqa: D401
        """Обработчик /newstory: создаёт активную историю, привязанную к группе.

        Ограничения MVP:
        - Команда доступна только в групповых чатах
        - Инициатор считается админом истории на уровне хендлеров (без БД)
        - Заголовок можно передать как аргумент: `/newstory Заголовок`
        """

        if (
            message.chat.type != ChatType.SUPERGROUP
            and message.chat.type != ChatType.GROUP
        ):
            await message.answer(M.GROUP_CHAT_ONLY)
            return

        session = session_factory()
        try:
            # 1) Зафиксировать/создать запись группы
            tg_group_id = int(message.chat.id)
            tg_group_title = (message.chat.title or "Группа").strip()
            group = (
                session.query(Group).filter(Group.telegram_id == tg_group_id).first()
            )
            if group is None:
                group = Group(telegram_id=tg_group_id, title=tg_group_title)
                session.add(group)
                session.flush()

            # 2) Проверка: в группе уже есть активная история?
            existing = find_active_story_by_group(session, tg_group_id)
            if existing is not None:
                await message.answer(M.GROUP_ALREADY_HAS_ACTIVE)
                return

            # 3) Определить заголовок
            user_title = _extract_title_from_text(message.text)
            default_title = f"История группы «{tg_group_title}»"
            title = user_title or default_title

            # 4) Создать историю через доменный сервис
            service = StoryService(session)
            story = service.create_story(
                title=title,
                description=None,
                group_id=group.id,
            )

            # 5) Автодобавление инициатора в очередь (MVP)
            tg_author = message.from_user
            if tg_author is not None:
                # Найти/создать пользователя
                user = (
                    session.query(User).filter(User.telegram_id == tg_author.id).first()
                )
                if user is None:
                    user = User(
                        telegram_id=tg_author.id,
                        username=tg_author.username,
                        first_name=tg_author.first_name,
                        last_name=tg_author.last_name,
                    )
                    session.add(user)
                    session.flush()

                queue = QueueService(session)
                try:
                    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
                except QueueConstraintError:
                    # Пользователь уже участвует в другой активной истории —
                    # допустимо для MVP
                    pass

            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

        await message.answer(
            (
                f"✅ Создана новая история: <b>{story.title}</b> (id={story.id}).\n"
                f"Инициатор становится админом истории (MVP).\n"
                f"Вы добавлены в очередь.\n"
                f"Дальше: пригласите игроков /join (до {config.max_queue_size}).\n"
                f"В личке: /mygames, /queue, отправьте идею текстом."
            ),
            reply_markup=kb_group_system(
                group_id=int(message.chat.id), story_id=story.id, is_admin=True
            ),
        )

    return router
