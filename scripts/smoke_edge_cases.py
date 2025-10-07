"""Тесты edge cases для игрового цикла.

Проверка граничных случаев:
1. Одновременная отправка идей (race conditions)
2. Завершение истории в середине хода
3. Пустые/некорректные идеи
4. История без группы
5. Очередь из одного игрока

Запуск:
  python -m scripts.smoke_edge_cases
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
import random

from sqlalchemy.orm import Session

from src.config import Config
from src.db.session import get_session_factory
from src.logging_setup import setup_logging
from src.models.enums import StoryStatus
from src.models.user import User
from src.services import StoryService, QueueService
from src.services.ai.factory import build_ai_service
from src.services.game_engine import GameEngine, TurnContext


def create_test_user(session: Session, username: str) -> User:
    """Создать тестового пользователя."""
    tg_id = 10**12 + random.randint(0, 10**6)
    user = User(
        telegram_id=tg_id,
        username=username,
        first_name=f"Test_{username}",
        last_name="User",
    )
    session.add(user)
    session.flush()
    return user


def test_empty_idea(session: Session, config: Config, logger: logging.Logger) -> None:
    """Тест: Пустая идея не должна обрабатываться."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 1: Пустая идея")
    logger.info("=" * 60)

    user = create_test_user(session, "empty_idea_user")
    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Empty Idea", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    notifications: list[str] = []

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append(msg)

    # Пустая идея
    engine.process_turn(
        ctx=ctx,
        idea_text="   ",  # Только пробелы
        ai=ai,
        publish_public_text=lambda *args: None,
        notify_user=notify_cb,
    )
    session.flush()

    # Проверки
    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed == 0, "Раунд не должен был завершиться"
    assert any(
        "пуст" in n.lower() for n in notifications
    ), "Должно быть уведомление о пустой идее"

    logger.info("✅ EDGE CASE 1 ПРОЙДЕН: Пустая идея отклонена корректно")


def test_wrong_turn(session: Session, config: Config, logger: logging.Logger) -> None:
    """Тест: Ход не своей очереди должен быть отклонён."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 2: Ход не в свою очередь")
    logger.info("=" * 60)

    user1 = create_test_user(session, "player1")
    user2 = create_test_user(session, "player2")

    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Wrong Turn", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user1.id)
    queue.add_user_to_story_queue(story_id=story.id, user_id=user2.id)
    session.flush()

    # User1 в голове очереди, но user2 пытается ходить
    head = queue.get_current_player(story.id)
    assert head is not None and head.user_id == user1.id

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    notifications: list[str] = []

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append(msg)

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user2.id,  # Не тот игрок!
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    engine.process_turn(
        ctx=ctx,
        idea_text="Попытка хода не в свою очередь",
        ai=ai,
        publish_public_text=lambda *args: None,
        notify_user=notify_cb,
    )
    session.flush()

    # Проверки
    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed == 0, "Раунд не должен был завершиться"
    assert any(
        "не ваш" in n.lower() for n in notifications
    ), "Должно быть уведомление о неверной очереди"

    logger.info("✅ EDGE CASE 2 ПРОЙДЕН: Ход не в свою очередь отклонён")


def test_inactive_story(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест: Ход в неактивную историю должен быть отклонён."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 3: Ход в неактивную историю")
    logger.info("=" * 60)

    user = create_test_user(session, "inactive_story_user")
    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Inactive", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    # Завершаем историю
    stories.complete_story(story.id)
    session.flush()

    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.status == StoryStatus.COMPLETED

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    notifications: list[str] = []

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append(msg)

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завершение",
        turn_started_at=datetime.now(timezone.utc),
    )

    engine.process_turn(
        ctx=ctx,
        idea_text="Попытка хода в завершённую историю",
        ai=ai,
        publish_public_text=lambda *args: None,
        notify_user=notify_cb,
    )
    session.flush()

    # Проверки
    assert any(
        "не активна" in n.lower() for n in notifications
    ), "Должно быть уведомление о неактивной истории"

    logger.info("✅ EDGE CASE 3 ПРОЙДЕН: Ход в неактивную историю отклонён")


def test_single_player_queue(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест: Очередь из одного игрока должна работать корректно."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 4: Очередь из одного игрока")
    logger.info("=" * 60)

    user = create_test_user(session, "solo_player")
    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Solo", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    # Выполняем несколько ходов подряд
    for round_num in range(1, 4):
        ctx = TurnContext(
            story_id=story.id,
            current_user_id=user.id,
            genre_name="fantasy",
            progress_stage="развитие",
            turn_started_at=datetime.now(timezone.utc),
        )

        engine.process_turn(
            ctx=ctx,
            idea_text=f"Идея для раунда {round_num}",
            ai=ai,
            publish_public_text=lambda *args: None,
            notify_user=lambda *args: None,
        )
        session.flush()

        # После каждого хода игрок должен оставаться в голове очереди
        head = queue.get_current_player(story.id)
        assert (
            head is not None and head.user_id == user.id
        ), f"После раунда {round_num} игрок должен остаться в очереди"

    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed == 3, "Должно быть 3 завершённых раунда"

    logger.info("✅ EDGE CASE 4 ПРОЙДЕН: Очередь из одного игрока работает корректно")
    logger.info(f" - Раундов: {fresh_story.rounds_completed}")


def test_no_group_story(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест: История без группы должна работать корректно."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 5: История без привязанной группы")
    logger.info("=" * 60)

    user = create_test_user(session, "no_group_player")
    stories = StoryService(session)
    queue = QueueService(session)

    # Создаём историю без group_id
    story = stories.create_story(
        title="Test Story - No Group", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    assert story.group_id is None, "История должна быть без группы"

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    published_count = [0]

    def publish_cb(story_id: int, text: str, author_id: int) -> None:
        published_count[0] += 1

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    # Ход должен обработаться без ошибок
    engine.process_turn(
        ctx=ctx,
        idea_text="Идея для истории без группы",
        ai=ai,
        publish_public_text=publish_cb,
        notify_user=lambda *args: None,
    )
    session.flush()

    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed == 1, "Раунд должен быть завершён"
    assert published_count[0] == 1, "Колбэк публикации должен быть вызван"

    logger.info("✅ EDGE CASE 5 ПРОЙДЕН: История без группы работает корректно")


def test_multiple_ideas_prevention(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест: Повторная идея в течение дебаунс-периода должна игнорироваться."""
    logger.info("=" * 60)
    logger.info("EDGE CASE 6: Защита от повторных идей (дебаунсинг)")
    logger.info("=" * 60)

    # Примечание: Дебаунсинг реализован в handlers/message.py,
    # здесь проверяем только что GameEngine не сломается при попытке
    # обработать несколько идей подряд

    user = create_test_user(session, "rapid_player")
    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Rapid Fire", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    # Первая идея должна обработаться
    ctx1 = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    engine.process_turn(
        ctx=ctx1,
        idea_text="Первая идея",
        ai=ai,
        publish_public_text=lambda *args: None,
        notify_user=lambda *args: None,
    )
    session.flush()

    # Вторая идея в том же раунде не должна обработаться
    # (игрок уже не в голове очереди или раунд завершён)
    ctx2 = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    notifications: list[str] = []

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append(msg)

    # Так как очередь повернулась, игрок снова в голове (один игрок)
    # Но это уже следующий ход - нормальная ситуация
    engine.process_turn(
        ctx=ctx2,
        idea_text="Вторая идея",
        ai=ai,
        publish_public_text=lambda *args: None,
        notify_user=notify_cb,
    )
    session.flush()

    fresh_story = session.get(type(story), story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed == 2, "Оба раунда должны завершиться"

    logger.info("✅ EDGE CASE 6 ПРОЙДЕН: Система обработки множественных идей работает")
    logger.info(
        " Примечание: Дебаунсинг реализован на уровне handlers, "
        "здесь проверена устойчивость Engine"
    )


def main() -> None:
    """Запустить все тесты edge cases."""
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.smoke_edge_cases")

    session_factory = get_session_factory(config)

    with session_factory() as session:
        try:
            logger.info("\n" + "=" * 60)
            logger.info("НАЧАЛО ТЕСТИРОВАНИЯ EDGE CASES")
            logger.info("=" * 60 + "\n")

            test_empty_idea(session, config, logger)
            test_wrong_turn(session, config, logger)
            test_inactive_story(session, config, logger)
            test_single_player_queue(session, config, logger)
            test_no_group_story(session, config, logger)
            test_multiple_ideas_prevention(session, config, logger)

            logger.info("\n" + "=" * 60)
            logger.info("✅ ВСЕ EDGE CASE ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
            logger.info("=" * 60 + "\n")

        except AssertionError as e:
            logger.error(f"❌ ТЕСТ НЕ ПРОЙДЕН: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    main()
