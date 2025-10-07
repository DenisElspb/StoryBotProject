"""Интеграционный smoke-тест полного игрового цикла.

Проверяет end-to-end сценарий:
1. Создание пользователей и истории
2. Добавление игроков в очередь
3. Полный цикл раунда: идея → генерация → публикация → ротация
4. Проверка канона, прогресса, шагов
5. Edge cases: таймауты, одновременные действия

Запуск:
  python -m scripts.smoke_full_cycle
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
import random

from sqlalchemy.orm import Session

from src.config import Config
from src.db.session import get_session_factory
from src.logging_setup import setup_logging
from src.models.enums import StepType, StoryStatus
from src.models.story import Story
from src.models.step import Step
from src.models.user import User
from src.services import StoryService, QueueService
from src.services.ai.factory import build_ai_service
from src.services.game_engine import GameEngine, TurnContext


def create_test_user(session: Session, username: str) -> User:
    """Создать тестового пользователя с уникальным telegram_id."""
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


def test_basic_cycle(session: Session, config: Config, logger: logging.Logger) -> None:
    """Тест 1: Базовый цикл раунда с одним игроком."""
    logger.info("=" * 60)
    logger.info("ТЕСТ 1: Базовый цикл раунда")
    logger.info("=" * 60)

    user = create_test_user(session, "player1")
    stories = StoryService(session)
    queue = QueueService(session)

    # Создаём историю и добавляем игрока в очередь
    story = stories.create_story(
        title="Test Story - Basic Cycle", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    # Проверяем, что игрок в очереди
    head = queue.get_current_player(story.id)
    assert head is not None, "Очередь пуста"
    assert head.user_id == user.id, "Неверный игрок в голове очереди"

    # Выполняем ход
    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    published_texts: list[str] = []
    notifications: list[tuple[int, str]] = []

    def publish_cb(story_id: int, text: str, author_id: int) -> None:
        published_texts.append(text)

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append((user_id, msg))

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=datetime.now(timezone.utc),
    )

    engine.process_turn(
        ctx=ctx,
        idea_text="Герой находит волшебный меч в древних руинах.",
        ai=ai,
        publish_public_text=publish_cb,
        notify_user=notify_cb,
    )
    session.flush()

    # Проверки
    steps = (
        session.query(Step)
        .filter(Step.story_id == story.id)
        .order_by(Step.order_index)
        .all()
    )

    assert len(steps) >= 2, f"Ожидалось минимум 2 шага, получено {len(steps)}"
    assert any(
        s.step_type == StepType.USER_IDEA_PRIVATE for s in steps
    ), "Нет приватной идеи"
    assert any(
        s.step_type == StepType.AI_CONTINUATION and s.public_text for s in steps
    ), "Нет публичного текста от ИИ"

    fresh_story = session.get(Story, story.id)
    assert fresh_story is not None
    assert fresh_story.canon_summary, "Канон не обновлён"
    assert fresh_story.rounds_completed == 1, "Раунд не завершён"
    assert len(published_texts) == 1, "Публикация не выполнена"
    assert len(notifications) >= 1, "Уведомления не отправлены"

    logger.info("✅ ТЕСТ 1 ПРОЙДЕН: Базовый цикл работает корректно")
    logger.info(f" - Шагов: {len(steps)}")
    logger.info(f" - Канон: {len(fresh_story.canon_summary)} символов")
    logger.info(f" - Раундов: {fresh_story.rounds_completed}")


def test_timeout_rotation(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест 2: Таймаут и автоматическая ротация очереди."""
    logger.info("=" * 60)
    logger.info("ТЕСТ 2: Таймаут и ротация очереди")
    logger.info("=" * 60)

    user1 = create_test_user(session, "timeout_player1")
    user2 = create_test_user(session, "timeout_player2")

    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Timeout", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user1.id)
    queue.add_user_to_story_queue(story_id=story.id, user_id=user2.id)
    session.flush()

    # Проверяем начальное состояние очереди
    head = queue.get_current_player(story.id)
    assert head is not None and head.user_id == user1.id, "User1 должен быть первым"

    # Симулируем таймаут: устанавливаем turn_started_at в прошлое
    head.turn_started_at = datetime.now(timezone.utc) - timedelta(
        hours=config.story_timeout_hours + 1
    )
    session.flush()

    # Выполняем ход с контекстом таймаута
    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    notifications: list[tuple[int, str]] = []
    rotated = False

    def notify_cb(user_id: int, msg: str) -> None:
        notifications.append((user_id, msg))

    def publish_cb(story_id: int, text: str, author_id: int) -> None:
        pass

    def on_rotated_cb(story_id: int) -> None:
        nonlocal rotated
        rotated = True

    ctx = TurnContext(
        story_id=story.id,
        current_user_id=user1.id,
        genre_name="fantasy",
        progress_stage="завязка",
        turn_started_at=head.turn_started_at,  # Используем устаревший таймстемп
    )

    engine.process_turn(
        ctx=ctx,
        idea_text="Идея игрока 1",
        ai=ai,
        publish_public_text=publish_cb,
        notify_user=notify_cb,
        on_queue_rotated=on_rotated_cb,
    )
    session.flush()

    # Проверки
    assert rotated, "Ротация не произошла при таймауте"
    new_head = queue.get_current_player(story.id)
    assert (
        new_head is not None and new_head.user_id == user2.id
    ), "После таймаута ход должен быть у user2"

    # Проверяем счётчик пропусков user1
    entries = queue.list_story_queue(story.id)
    user1_entry = next((e for e in entries if e.user_id == user1.id), None)
    assert user1_entry is not None, "User1 не найден в очереди"
    assert user1_entry.consecutive_skips == 1, "Счётчик пропусков не увеличился"

    logger.info("✅ ТЕСТ 2 ПРОЙДЕН: Таймаут и ротация работают корректно")
    logger.info(f" - Пропусков у user1: {user1_entry.consecutive_skips}")
    logger.info(f" - Текущий игрок: user2 (id={user2.id})")


def test_auto_exclusion(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест 3: Автоисключение после 3 пропусков."""
    logger.info("=" * 60)
    logger.info("ТЕСТ 3: Автоисключение при 3 пропусках")
    logger.info("=" * 60)

    user1 = create_test_user(session, "skipper")
    user2 = create_test_user(session, "active_player")

    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Auto Exclusion", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user1.id)
    queue.add_user_to_story_queue(story_id=story.id, user_id=user2.id)
    session.flush()

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    # Симулируем 3 пропуска подряд для user1
    for skip_num in range(3):
        head = queue.get_current_player(story.id)
        assert head is not None and head.user_id == user1.id, f"Пропуск {skip_num + 1}"

        # Устанавливаем таймаут
        head.turn_started_at = datetime.now(timezone.utc) - timedelta(
            hours=config.story_timeout_hours + 1
        )
        session.flush()

        ctx = TurnContext(
            story_id=story.id,
            current_user_id=user1.id,
            genre_name="fantasy",
            progress_stage="завязка",
            turn_started_at=head.turn_started_at,
        )

        engine.process_turn(
            ctx=ctx,
            idea_text=None,
            ai=ai,
            publish_public_text=lambda *args: None,
            notify_user=lambda *args: None,
        )
        session.flush()

        # После каждого пропуска user1 перемещается в конец
        # Делаем один успешный ход user2, чтобы вернуть очередь к user1
        head2 = queue.get_current_player(story.id)
        if head2 and head2.user_id == user2.id:
            ctx2 = TurnContext(
                story_id=story.id,
                current_user_id=user2.id,
                genre_name="fantasy",
                progress_stage="завязка",
                turn_started_at=datetime.now(timezone.utc),
            )
            engine.process_turn(
                ctx=ctx2,
                idea_text=f"Идея от user2 на итерации {skip_num + 1}",
                ai=ai,
                publish_public_text=lambda *args: None,
                notify_user=lambda *args: None,
            )
            session.flush()

    # После 3 пропусков user1 должен быть исключён
    entries = queue.list_story_queue(story.id)
    user1_in_queue = any(e.user_id == user1.id for e in entries)

    assert not user1_in_queue, "User1 не исключён после 3 пропусков"
    assert len(entries) == 1, "В очереди должен остаться только user2"
    assert entries[0].user_id == user2.id, "В очереди должен быть user2"

    logger.info("✅ ТЕСТ 3 ПРОЙДЕН: Автоисключение работает корректно")
    logger.info(" - User1 исключён после 3 пропусков")
    logger.info(" - В очереди остался только user2")


def test_story_completion(
    session: Session, config: Config, logger: logging.Logger
) -> None:
    """Тест 4: Завершение истории при достижении лимита раундов."""
    logger.info("=" * 60)
    logger.info("ТЕСТ 4: Завершение истории")
    logger.info("=" * 60)

    user = create_test_user(session, "finisher")
    stories = StoryService(session)
    queue = QueueService(session)

    story = stories.create_story(
        title="Test Story - Completion", description=None, group_id=None
    )
    queue.add_user_to_story_queue(story_id=story.id, user_id=user.id)
    session.flush()

    ai = build_ai_service(config)
    engine = GameEngine(session=session, config=config)

    # Выполняем раунды до достижения лимита
    # (используем max_rounds_per_story или 2 раунда для быстроты теста)
    target_rounds = min(config.max_rounds_per_story, 2)

    for round_num in range(target_rounds):
        ctx = TurnContext(
            story_id=story.id,
            current_user_id=user.id,
            genre_name="fantasy",
            progress_stage="завершение"
            if round_num == target_rounds - 1
            else "развитие",
            turn_started_at=datetime.now(timezone.utc),
        )

        engine.process_turn(
            ctx=ctx,
            idea_text=f"Поворот сюжета {round_num + 1}",
            ai=ai,
            publish_public_text=lambda *args: None,
            notify_user=lambda *args: None,
        )
        session.flush()

    # Проверяем, что история достигла целевого количества раундов
    fresh_story = session.get(Story, story.id)
    assert fresh_story is not None
    assert fresh_story.rounds_completed >= target_rounds, (
        f"История не достигла целевого количества раундов: "
        f"{fresh_story.rounds_completed} < {target_rounds}"
    )

    # В реальном сценарии handler должен вызвать complete_story
    # Здесь симулируем это
    stories.complete_story(story.id)
    session.flush()

    final_story = session.get(Story, story.id)
    assert final_story is not None
    assert final_story.status == StoryStatus.COMPLETED, "История не завершена"

    logger.info("✅ ТЕСТ 4 ПРОЙДЕН: Завершение истории работает корректно")
    logger.info(f" - Раундов: {final_story.rounds_completed}")
    logger.info(f" - Статус: {final_story.status.value}")


def main() -> None:
    """Запустить все интеграционные тесты."""
    config = Config()
    setup_logging(config)
    logger = logging.getLogger("scripts.smoke_full_cycle")

    session_factory = get_session_factory(config)

    with session_factory() as session:
        try:
            logger.info("\n" + "=" * 60)
            logger.info("НАЧАЛО ИНТЕГРАЦИОННОГО ТЕСТИРОВАНИЯ")
            logger.info("=" * 60 + "\n")

            test_basic_cycle(session, config, logger)
            test_timeout_rotation(session, config, logger)
            test_auto_exclusion(session, config, logger)
            test_story_completion(session, config, logger)

            logger.info("\n" + "=" * 60)
            logger.info("✅ ВСЕ ИНТЕГРАЦИОННЫЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
            logger.info("=" * 60 + "\n")

        except AssertionError as e:
            logger.error(f"❌ ТЕСТ НЕ ПРОЙДЕН: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    main()
