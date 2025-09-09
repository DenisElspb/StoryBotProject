## GameEngine — рекомендации по интеграции (MVP)

### Назначение
- **GameEngine** оркестрирует ход: принять приватную идею → сгенерировать публичное продолжение (ИИ) → обновить канон → повернуть очередь → уведомить и опубликовать.
- Публикация в группу и уведомления в личку передаются через колбэки, чтобы не тянуть aiogram внутрь сервиса.

### Колбэки
- **publish_public_text(story_id, public_text, author_user_id)**: публикация в read‑only группу.
- **notify_user(user_id, message)**: сообщение в личный чат.

### Быстрый старт
1. Создайте **AIService** (через фабрику или напрямую).
2. Создайте **GameEngine** с активной `Session` и `Config`.
3. Сформируйте **TurnContext**: `story_id`, `current_user_id`, `genre_name`, `progress_stage`, `turn_started_at`.
4. Реализуйте колбэки `publish_public_text` и `notify_user` (aiogram).
5. Вызовите `engine.process_turn(...)` из хэндлера идеи.

### Пример интеграции (минимум)
```python
from datetime import datetime
from sqlalchemy.orm import Session
from src.config import Config
from src.services import GameEngine, TurnContext, build_ai_service

def handle_user_idea(session: Session, user_id: int, story_id: int, idea: str) -> None:
    config = Config()
    ai = build_ai_service(config=config)
    engine = GameEngine(session=session, config=config)

    # Подберите жанр и стадию прогресса под вашу логику
    ctx = TurnContext(
        story_id=story_id,
        current_user_id=user_id,
        genre_name="adventure",
        progress_stage="развитие",
        turn_started_at=datetime.utcnow(),
    )

    def publish_public_text(story_id: int, public_text: str, author_user_id: int) -> None:
        # Отправьте public_text в публичную группу через aiogram
        ...

    def notify_user(uid: int, message: str) -> None:
        # Отправьте message пользователю uid в личку через aiogram
        ...

    engine.process_turn(
        ctx=ctx,
        idea_text=idea,
        ai=ai,
        publish_public_text=publish_public_text,
        notify_user=notify_user,
    )
```

### Прогресс и таймауты
- Таймаут проверяется внутри `process_turn` через `QueueService.rotate_on_timeout` с `Config.story_timeout_hours`.
- `turn_started_at` установите при начале хода пользователя; храните в состоянии (в БД/кэше/памяти в MVP).
- После успешного хода сбрасывается счётчик пропусков и выполняется ротация.

### Валидация идей
- Предварительная и пост‑модерация выполняется контент‑фильтром `AIService`.
- При нарушении политика контента поднимается `ContentPolicyError`; ход не выполняется, пользователю отправьте уведомление.

### Публичное vs приватное
- Приватная идея сохраняется как `Step` с типом `USER_IDEA_PRIVATE` (не публиковать).
- Генерация ИИ сохраняется как `Step` с типом `AI_CONTINUATION` (опубликовать в группе).
- Канон обновляется по публичному тексту сцены и обрезается до ~800 слов на уровне домена.

### Где вызывать
- Вызов из хэндлера `/idea` или обработки текстовых сообщений в личке.
- Комбинируйте с `QueueService` для операций вступления/выхода и админским `/skip`.

### См. также
- `docs/queue_service_usage.md` — операции очереди и примеры.
