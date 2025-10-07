"""
Фабричные функции для сборки AIService с провайдером OpenAI.
"""

from __future__ import annotations

import logging

from src.config import Config

from .openai import OpenAIProvider
from .mock import MockProvider
from .service import AIService


def build_openai_service(config: Config) -> AIService:
    """Создать AIService, настроенный на OpenAI (gpt-5-mini по умолчанию)."""

    logger = logging.getLogger("ai.openai")
    provider = OpenAIProvider(
        api_key=config.openai_api_key,
        model=config.openai_model,
        base_url=getattr(config, "openai_base_url", None),
        timeout_seconds=30.0,
        max_retries=2,
        stream=False,
        logger=logger,
    )
    return AIService(config=config, provider=provider, logger=logger)


def build_ai_service(config: Config) -> AIService:
    """Выбрать провайдера по переменной окружения AI_PROVIDER (openai|mock)."""

    import os

    provider_name = os.getenv("AI_PROVIDER", "openai").lower().strip()
    if provider_name == "mock":
        logger = logging.getLogger("ai.mock")
        provider = MockProvider()
        return AIService(config=config, provider=provider, logger=logger)
    # По умолчанию OpenAI; ModelRouter будет подключен в AIService
    return build_openai_service(config)
