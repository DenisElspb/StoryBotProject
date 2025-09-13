"""Обработка текстовых сообщений в личке как идей (MVP).

Алгоритм:
- Приходит текст в приватном чате → проверяем, есть ли активная история у пользователя
- Проверяем, его ли это ход (голова очереди). Если нет — просим дождаться своей очереди
- Передаём идею в GameEngine, который генерирует сцену и обновляет канон
- Публикацию в группу и уведомления делаем через колбэки-заглушки (MVP)
"""

from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message
from sqlalchemy.orm import Session, sessionmaker

from src.config import Config
from src.models.enums import StoryStatus
from src.models.queue import QueueEntry
from src.models.story import Story
from src.models.user import User
from src.services.ai.factory import build_ai_service
from src.services.game_engine import GameEngine, TurnContext
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.services.genre_service import GenreManager
from src.services.utils import progress_stage_from_rounds


def get_router(session_factory: sessionmaker[Session], config: Config) -> Router:
    """Создать и вернуть router для обработки текстов как идей."""

    router = Router(name="message-router")

    @router.message(F.chat.type == ChatType.PRIVATE, F.text & ~F.text.startswith("/"))
    async def on_private_text(message: Message) -> None:  # noqa: D401
        """Текст в личке без слеша трактуем как идею для текущей истории."""

        session = session_factory()
        try:
            tg = message.from_user
            if tg is None:
                return
            user = session.query(User).filter(User.telegram_id == tg.id).first()
            if user is None:
                await message.answer("Сначала используйте /start.")
                return

            # Определим активную историю через участие в очереди
            entry = (
                session.query(QueueEntry)
                .filter(QueueEntry.user_id == user.id)
                .order_by(QueueEntry.created_at.desc())
                .first()
            )
            if entry is None:
                await message.answer(
                    "У вас сейчас нет активной истории. Используйте /mygames."
                )
                return

            story = session.get(Story, entry.story_id)
            if story is None or story.status != StoryStatus.ACTIVE:
                await message.answer("История не активна.")
                return

            queue = QueueService(session)
            head = queue.get_current_player(story.id)
            if head is None or head.user_id != user.id:
                await message.answer(
                    "Сейчас не ваш ход. Дождитесь своей очереди или проверьте /queue."
                )
                return

            # Собираем контекст и сервисы
            ai = build_ai_service(config)
            stories = StoryService(session)
            engine = GameEngine(
                session=session,
                config=config,
                story_service=stories,
                queue_service=queue,
            )

            # Жанр: берём из конфигурации (DEFAULT_GENRE), валидируем по GenreManager
            genre_name = config.default_genre
            try:
                gm = GenreManager()
                if genre_name not in gm.list_names():
                    names = gm.list_names()
                    genre_name = names[0] if names else genre_name
            except Exception:
                pass

            # Стадия прогресса по rounds_completed
            progress_stage = progress_stage_from_rounds(story.rounds_completed)
            ctx = TurnContext(
                story_id=story.id,
                current_user_id=user.id,
                genre_name=genre_name,
                progress_stage=progress_stage,
                turn_started_at=datetime.now(timezone.utc),
            )

            notifications: list[str] = []

            # Идемпотентность: простейший дебаунс по времени (10 секунд)
            user_meta_key = f"last_idea_ts_{user.id}"
            from time import monotonic

            if not hasattr(message.bot, "_idea_ts"):
                setattr(message.bot, "_idea_ts", {})
            idea_ts = getattr(message.bot, "_idea_ts")
            now = monotonic()
            last = idea_ts.get(user_meta_key, 0)
            if now - last < 10:
                await message.answer(
                    "Идея уже принята. Подождите немного и попробуйте снова."
                )
                return
            idea_ts[user_meta_key] = now

            def publish_public_text(
                story_id: int, public_text: str, author_user_id: int
            ) -> None:
                # MVP: публикацию в группу реализуем на этапе 6; пока уведомим автора
                if author_user_id == user.id:
                    notifications.append(
                        "Продолжение сгенерировано. "
                        "Публикация в группу — в ближайшее время."
                    )

            def notify_user(user_id: int, text: str) -> None:
                # Сохраняем уведомления, отправим после завершения процессинга
                if user_id == user.id and text:
                    notifications.append(text)

            idea_text = (message.text or "").strip()
            if not idea_text:
                await message.answer("Текст идеи пуст.")
                return

            # Атомарная транзакция хода (savepoint, т.к. сессия уже активна)
            with session.begin_nested():
                engine.process_turn(
                    ctx=ctx,
                    idea_text=idea_text,
                    ai=ai,
                    publish_public_text=publish_public_text,
                    notify_user=notify_user,
                )

            # Отправим накопленные уведомления (если есть)
            if notifications:
                for note in notifications:
                    await message.answer(note)
            else:
                await message.answer(
                    "Идея принята. Продолжение сгенерировано "
                    "и будет опубликовано в группе."
                )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
