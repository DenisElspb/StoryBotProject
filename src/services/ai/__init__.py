"""Пакет провайдеров ИИ и фасад‑сервисов."""

from .base import AIProvider, AIProviderError
from .openai import OpenAIProvider
from .mock import MockProvider
from .service import AIService

__all__ = [
    "AIProvider",
    "AIProviderError",
    "OpenAIProvider",
    "MockProvider",
    "AIService",
]
