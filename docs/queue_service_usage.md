## QueueService — краткое руководство по использованию (MVP)

### Назначение
Централизованное управление очередью участников истории: добавление/удаление, текущий игрок, ротация, таймауты и автоисключение после 3 пропусков подряд.

### Ограничения MVP
- Один пользователь может состоять только в одной активной истории (гарантируется БД и сервисом).
- Счётчик подряд пропущенных ходов хранится в памяти процесса (не персистентен).

### Основные методы
- `list_story_queue(story_id: int) -> list[QueueEntry]` — список участников по возрастанию позиции.
- `get_current_player(story_id: int) -> Optional[QueueEntry]` — текущий игрок (первая позиция).
- `add_user_to_story_queue(story_id: int, user_id: int) -> QueueEntry` — добавить в конец очереди. Бросает `QueueConstraintError`, если пользователь уже участвует в другой активной истории.
- `remove_user_from_story_queue(story_id: int, user_id: int) -> bool` — удалить из очереди и перекомпоновать позиции.
- `move_first_to_end(story_id: int) -> Optional[QueueEntry]` — ротация: первый → в конец.
- `is_turn_timed_out(turn_started_at: datetime, timeout_hours: int) -> bool` — проверка таймаута хода.
- `rotate_on_timeout(story_id: int, current_user_id: int, turn_started_at: datetime, timeout_hours: int) -> Optional[QueueEntry]` — если ход протух, регистрирует пропуск и крутит очередь.
- `register_skip(story_id: int, user_id: int) -> int` — увеличить счётчик подряд пропусков; при достижении 3 автоисключает из очереди.
- `reset_skip_counter(story_id: int, user_id: int) -> None` — сбросить счётчик после успешного хода.

### Интеграция в игровой цикл
```python
from datetime import datetime
from sqlalchemy.orm import Session
from src.config import Config
from src.services import QueueService

def process_turn(session: Session, story_id: int, user_id: int, turn_started_at: datetime, config: Config) -> None:
    q = QueueService(session)

    # Проверка таймаута и возможная ротация
    rotated = q.rotate_on_timeout(
        story_id=story_id,
        current_user_id=user_id,
        turn_started_at=turn_started_at,
        timeout_hours=config.story_timeout_hours,
    )
    if rotated is not None:
        session.flush()  # фиксация изменений в рамках транзакции вызывающего кода
        return

    # ...игрок успел вне таймаута: принять идею, сгенерировать сцену...
    # По завершении успешного хода — сброс счётчика пропусков и ротация
    q.reset_skip_counter(story_id=story_id, user_id=user_id)
    q.move_first_to_end(story_id=story_id)
    session.flush()

def join_story(session: Session, story_id: int, user_id: int) -> None:
    q = QueueService(session)
    q.add_user_to_story_queue(story_id=story_id, user_id=user_id)
    session.flush()

def leave_story(session: Session, story_id: int, user_id: int) -> None:
    q = QueueService(session)
    q.remove_user_from_story_queue(story_id=story_id, user_id=user_id)
    session.flush()
```

### Рекомендации
- Используйте значение `Config.story_timeout_hours` для единообразной проверки таймаутов.
- После любого успешного хода обязательно вызывайте `reset_skip_counter(...)`.
- Для команды администратора `/skip` комбинируйте `register_skip(...)` и `move_first_to_end(...)`.
- В дальнейшем, при необходимости персистентности счётчиков пропусков, потребуется миграция и хранение статистики в БД.
