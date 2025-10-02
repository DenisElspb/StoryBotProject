"""Единые короткие сообщения для пользователей.

Используются во всех хендлерах для единообразия UX.
"""

from __future__ import annotations


class M:
    """Набор коротких сообщений (RU)."""

    PRIVATE_ONLY = "Команда доступна только в личном чате."
    GROUP_ONLY = "Команда доступна только в группе."
    GROUP_CHAT_ONLY = "Команда доступна только в групповом чате."
    START_FIRST = "Сначала используйте /start."
    NO_ACTIVE_STORY = "У вас нет активных историй."
    NOT_YOUR_TURN = "Сейчас не ваш ход. Дождитесь очереди или проверьте /queue."
    QUEUE_EMPTY = "Очередь пуста. Создайте историю и добавьте игроков."
    ADMIN_REQUIRED = "Недостаточно прав: требуется администратор чата."
    BOT_CANNOT_JOIN = "Бот не участвует в истории."
    GROUP_NO_STORY_USE_NEW = (
        "В этой группе ещё не создана история. Используйте /newstory."
    )
    ACTIVE_STORY_NOT_FOUND = "Активная история не найдена."
    ACTIVE_STORY_NOT_FOUND_USE_NEW = (
        "Активная история не найдена. Используйте /newstory."
    )
    ALREADY_IN_STORY = "Вы уже участвуете в этой истории."
    QUEUE_LIMIT_REACHED = "Уже достигнуто максимальное количество участников."
    ADDED_TO_QUEUE = "Вы добавлены в очередь текущей истории."
    SEND_IDEA_PROMPT = "Пришлите вашу идею текстом следующим сообщением."
    IDEA_ALREADY_ACCEPTED = "Идея уже принята. Подождите немного и попробуйте снова."
    IDEA_ACCEPTED = (
        "Идея принята. Продолжение сгенерировано и будет опубликовано в группе."
    )
    INACTIVE_STORY = "История не активна."
    EMPTY_IDEA_TEXT = "Текст идеи пуст."
    GROUP_ALREADY_HAS_ACTIVE = "В этой группе уже есть активная история."
    SKIP_NOT_ALLOWED_SINGLE = "Пропуск недоступен: в истории только один участник."

    @staticmethod
    def story_no_public_scenes(title: str) -> str:
        return f"История <b>{title}</b> пока не имеет опубликованных сцен."

    @staticmethod
    def story_header(title: str) -> str:
        return f"<b>📖 {title}</b>\n"

    TRUNCATED_SUFFIX = "\n\n… (усечено)"

    @staticmethod
    def too_many_requests(remaining_seconds: float) -> str:
        secs = int(remaining_seconds) + (
            1 if remaining_seconds - int(remaining_seconds) > 0 else 0
        )
        # Минимум 1 секунда для дружественного UX
        secs = max(1, secs)
        return f"Слишком часто. Попробуйте снова через {secs} с."

    # ------------------------- Личные уведомления -------------------------
    @staticmethod
    def joined_queue(title: str) -> str:
        return (
            f"✅ Вы вступили в очередь истории <b>{title}</b>.\n"
            "Дождитесь своего хода — мы уведомим вас, когда можно отправлять идею."
        )

    @staticmethod
    def turn_now(title: str) -> str:
        return (
            f"👉 Сейчас ваш ход в истории <b>{title}</b>.\n"
            "Пришлите вашу идею следующим сообщением."
        )

    @staticmethod
    def turn_skipped(title: str) -> str:
        return (
            f"⏳ Ваш ход в истории <b>{title}</b> пропущен.\n"
            "Вы перемещены в конец очереди. Следите за уведомлениями."
        )
