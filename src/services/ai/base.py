"""
Базовые интерфейсы и исключения для AI‑провайдеров.

Определяет абстрактный класс `AIProvider` с методами высокого уровня
для генерации сцены и обновления канона на основе подготовленных
сообщений (role/content) от `PromptBuilder`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Dict, Optional


class AIProviderError(RuntimeError):
    """Обёртка ошибок провайдера ИИ."""


Messages = List[Dict[str, str]]


class AIProvider(ABC):
    """Интерфейс провайдера ИИ.

    Ожидается, что реализация использует chat‑модель с сообщениями
    формата {"role": "system"|"user"|"assistant", "content": "..."}.
    """

    @abstractmethod
    def generate_scene(
        self,
        *,
        messages: Messages,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        top_p: Optional[float] = None,
    ) -> str:
        """Сгенерировать продолжение сцены по входным сообщениям."""

    @abstractmethod
    def update_canon(
        self,
        *,
        messages: Messages,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        top_p: Optional[float] = None,
    ) -> str:
        """Сгенерировать обновлённый канон по входным сообщениям."""
