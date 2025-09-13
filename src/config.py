"""
Конфигурация проекта StoryBot
"""

import os
from typing import Optional, List
from dotenv import load_dotenv


class Config:
    """Класс для управления конфигурацией проекта"""

    def __init__(self) -> None:
        """Инициализация конфигурации"""
        # Загрузка переменных окружения
        load_dotenv()

        # Telegram Bot
        self.bot_token: str = self._get_required_env("BOT_TOKEN")

        # Группы и участники
        self.public_group_id: Optional[int] = self._get_optional_int("PUBLIC_GROUP_ID")
        self.admin_user_ids: List[int] = self._parse_admin_ids()

        # OpenAI
        self.openai_api_key: str = self._get_required_env("OPENAI_API_KEY")
        # Модель берём из окружения; дефолт для тестов через Polza.ai
        self.openai_model: str = os.getenv("OPENAI_MODEL", "openai/gpt-4.1-nano")
        # Поддержка совместимых шлюзов (например, Polza.ai)
        self.openai_base_url: Optional[str] = os.getenv("OPENAI_BASE_URL")

        # База данных
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///data/storybot.db")

        # Логирование
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO")
        self.log_file: Optional[str] = os.getenv("LOG_FILE")

        # Настройки игры (обновлено под ТЗ: 6-10 часов)
        self.story_timeout_hours: int = int(os.getenv("STORY_TIMEOUT_HOURS", "8"))
        self.max_story_length: int = int(os.getenv("MAX_STORY_LENGTH", "1000"))

        # Настройки канона
        self.canon_max_length: int = int(os.getenv("CANON_MAX_LENGTH", "800"))

        # Настройки историй
        self.max_rounds_per_story: int = int(os.getenv("MAX_ROUNDS_PER_STORY", "10"))
        self.min_rounds_per_story: int = int(os.getenv("MIN_ROUNDS_PER_STORY", "7"))
        self.max_queue_size: int = int(os.getenv("MAX_QUEUE_SIZE", "6"))
        # Жанр по умолчанию для генерации сцен (если не задано в истории)
        self.default_genre: str = os.getenv("DEFAULT_GENRE", "fantasy")

    def _get_required_env(self, key: str) -> str:
        """Получение обязательной переменной окружения"""
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Не установлена обязательная переменная окружения: {key}")
        return value

    def _get_optional_int(self, key: str) -> Optional[int]:
        """Получение опциональной числовой переменной окружения"""
        value = os.getenv(key)
        if value:
            try:
                return int(value)
            except ValueError:
                raise ValueError(f"Неверный формат числовой переменной {key}: {value}")
        return None

    def _parse_admin_ids(self) -> List[int]:
        """Парсинг списка ID администраторов"""
        admin_ids_str = os.getenv("ADMIN_USER_IDS", "")
        if not admin_ids_str:
            return []

        try:
            return [
                int(id_str.strip())
                for id_str in admin_ids_str.split(",")
                if id_str.strip()
            ]
        except ValueError:
            raise ValueError(f"Неверный формат ADMIN_USER_IDS: {admin_ids_str}")

    def validate(self) -> bool:
        """Проверка корректности конфигурации"""
        try:
            # Проверка обязательных полей
            assert self.bot_token, "BOT_TOKEN не установлен"
            assert self.openai_api_key, "OPENAI_API_KEY не установлен"

            # Проверка числовых значений
            assert (
                6 <= self.story_timeout_hours <= 10
            ), "STORY_TIMEOUT_HOURS должен быть между 6 и 10"
            assert self.max_story_length > 0, "MAX_STORY_LENGTH должен быть больше 0"
            assert self.canon_max_length > 0, "CANON_MAX_LENGTH должен быть больше 0"
            assert (
                self.min_rounds_per_story <= self.max_rounds_per_story
            ), "MIN_ROUNDS_PER_STORY должен быть <= MAX_ROUNDS_PER_STORY"
            assert (
                4 <= self.max_queue_size <= 6
            ), "MAX_QUEUE_SIZE должен быть между 4 и 6"

            return True
        except AssertionError as e:
            raise ValueError(f"Ошибка конфигурации: {e}")

    def is_admin(self, user_id: int) -> bool:
        """Проверка, является ли пользователь администратором"""
        return user_id in self.admin_user_ids
