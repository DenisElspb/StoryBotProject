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
from src.models.user import User
from src.services.ai.factory import build_ai_service
from src.services.ai.base import AIProviderError
from src.services.ai.content_filter import ContentPolicyError
from src.services.game_engine import GameEngine, TurnContext
from src.services.queue_service import QueueService
from src.services.story_service import StoryService
from src.services.genre_service import GenreManager
from src.services.utils import progress_stage_from_rounds, find_active_story_by_user
from src.services.messages import M
from src.services.debounce import debounce_singleton
from src.services.group_service import GroupService
from src.services.private_chat_service import PrivateChatService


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
                await message.answer(M.START_FIRST)
                return

            # Определим активную историю через утилиту
            story = find_active_story_by_user(session, tg.id)
            if story is None:
                await message.answer(M.NO_ACTIVE_STORY)
                return
            if story.status != StoryStatus.ACTIVE:
                await message.answer(M.INACTIVE_STORY)
                return

            queue = QueueService(session)
            head = queue.get_current_player(story.id)
            if head is None or head.user_id != user.id:
                await message.answer(M.NOT_YOUR_TURN)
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

            # Жанр: берём из истории, если не задан - используем дефолтный
            genre_name = (
                story.genre
                if hasattr(story, "genre") and story.genre
                else config.default_genre
            )
            try:
                gm = GenreManager()
                if genre_name not in gm.list_names():
                    names = gm.list_names()
                    genre_name = names[0] if names else genre_name
            except Exception:
                pass

            # Стадия прогресса по rounds_completed
            progress_stage = progress_stage_from_rounds(
                story.rounds_completed, max_rounds=config.max_rounds_per_story
            )
            ctx = TurnContext(
                story_id=story.id,
                current_user_id=user.id,
                genre_name=genre_name,
                progress_stage=progress_stage,
                turn_started_at=datetime.now(timezone.utc),
            )

            notifications: list[str] = []
            publish_args: list[tuple[int, str, int]] = []
            rotated_flag = False

            # Дебаунс через сервис (10 секунд)
            user_meta_key = f"last_idea_ts_{user.id}"
            if not debounce_singleton.allow(user_meta_key, min_interval_seconds=10):
                await message.answer(M.IDEA_ALREADY_ACCEPTED)
                return

            def publish_public_text(
                story_id: int, public_text: str, author_user_id: int
            ) -> None:
                # Сохраняем параметры публикации; отправим в группу после коммита
                publish_args.append((story_id, public_text, author_user_id))

            def notify_user(user_id: int, text: str) -> None:
                # Сохраняем уведомления, отправим после завершения процессинга
                if user_id == user.id and text:
                    notifications.append(text)

            idea_text = (message.text or "").strip()
            if not idea_text:
                await message.answer(M.EMPTY_IDEA_TEXT)
                return

            # Перед обработкой хода перечитываем историю из БД,
            # чтобы учесть возможное завершение другим игроком
            fresh_story = stories.get_by_id(story.id)
            if fresh_story.status != StoryStatus.ACTIVE:
                await message.answer(M.INACTIVE_STORY)
                return

            # Выполняем ход и коммитим изменения явно,
            # чтобы избежать конфликтов транзакций
            def on_queue_rotated_cb(sid: int) -> None:
                nonlocal rotated_flag
                rotated_flag = True

            try:
                engine.process_turn(
                    ctx=ctx,
                    idea_text=idea_text,
                    ai=ai,
                    publish_public_text=publish_public_text,
                    notify_user=notify_user,
                    on_queue_rotated=on_queue_rotated_cb,
                )
                session.commit()
            except ContentPolicyError as e:
                # Идея нарушает контент-политику
                await message.answer(
                    f"❌ Идея отклонена модерацией: {str(e)}\n\n"
                    "Пожалуйста, отправьте другую идею, которая соответствует правилам."
                )
                return
            except AIProviderError as e:
                # Проблема с API провайдера ИИ
                await message.answer(
                    f"⚠️ Временная проблема с сервисом ИИ: {str(e)}\n\n"
                    "Попробуйте отправить идею через несколько минут."
                )
                return

            # Публикация в группу (после успешного коммита)
            publication_failed = False
            if publish_args:
                gs = GroupService(
                    session=session,
                    bot=message.bot,  # type: ignore[arg-type]
                    config=config,
                )
                for s_id, pub_text, author_id in publish_args:
                    try:
                        await gs.publish_public_scene(
                            story_id=s_id,
                            public_text=pub_text,
                            author_user_id=author_id,
                        )
                    except Exception as e:
                        # Критическая ошибка публикации: логируем и уведомляем
                        publication_failed = True
                        import logging

                        logging.getLogger(__name__).error(
                            f"Failed to publish scene: story_id={s_id}, error={e}",
                            exc_info=True,
                        )

                # Авто‑финализация, если достигнут лимит раундов
                # Перечитываем историю, чтобы иметь актуальные rounds_completed
                updated = stories.get_by_id(story.id)
                if updated.rounds_completed >= config.max_rounds_per_story:
                    stories.complete_story(updated.id)
                    session.commit()  # Немедленно фиксируем завершение в БД
                    try:
                        await gs.publish_final_message(story_id=updated.id)
                    except Exception as e:
                        import logging

                        logging.getLogger(__name__).error(
                            f"Failed to publish final message: story_id={updated.id}, error={e}"
                        )
                    # После финала — разрешить участникам писать в группу
                    # (снять read-only)
                    try:
                        grp = updated.group
                        if grp and grp.telegram_id:
                            await gs.disable_read_only_group(
                                chat_id=int(grp.telegram_id)
                            )
                    except Exception:
                        # Тихий фоллбэк: отсутствие прав бота не должно ломать UX
                        pass

            # Уведомим следующего игрока, если очередь перешла к другому пользователю
            try:
                # Повторно прочитаем историю и проверим статус
                post_story = stories.get_by_id(story.id)
                if post_story.status == StoryStatus.ACTIVE:
                    head_after = queue.get_current_player(post_story.id)
                    if head_after is not None and head_after.user_id != user.id:
                        pcs = PrivateChatService(
                            session=session,
                            bot=message.bot,  # type: ignore[arg-type]
                            config=config,
                        )
                        await pcs.notify_next_player(story_id=post_story.id)
            except Exception:
                # Не блокируем основной поток в случае ошибок уведомления
                pass

            # Если была таймаутная ротация — уведомим нового текущего игрока
            if rotated_flag:
                try:
                    pcs = PrivateChatService(
                        session=session,
                        bot=message.bot,  # type: ignore[arg-type]
                        config=config,
                    )
                    await pcs.notify_next_player(story_id=story.id)
                except Exception:
                    pass

            # Отправим накопленные уведомления (если есть)
            if notifications:
                for note in notifications:
                    await message.answer(note)
            else:
                response = M.IDEA_ACCEPTED
                if publication_failed:
                    response += (
                        "\n\n⚠️ Внимание: при публикации в группу возникла ошибка. "
                        "Ваш ход зафиксирован, но текст может не появиться в группе."
                    )
                await message.answer(response)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return router
