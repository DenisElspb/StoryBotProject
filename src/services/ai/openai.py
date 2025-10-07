"""
Реализация AIProvider на базе OpenAI Chat Completions API.
"""

from __future__ import annotations

import logging
from typing import Optional

from openai import OpenAI  # type: ignore[import-not-found]

from .base import AIProvider, AIProviderError, Messages


class OpenAIProvider(AIProvider):
    """Провайдер OpenAI (chat.completions).

    Параметры по умолчанию:
      - stream: False (OFF)
      - timeout: 30 секунд
      - max_retries: 2
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        stream: bool = False,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._model = (model or "").strip()
        self._stream = stream
        self._logger = logger or logging.getLogger(__name__)
        # Клиент OpenAI v1.x. Санитизируем ключ от случайных пробелов/переводов строк.
        sanitized_key = (api_key or "").strip()
        if base_url:
            normalized_base = base_url.strip()
            # Если схема не указана (например, "api.polza.ai/api/v1"), добавим https://
            if not normalized_base.lower().startswith(("http://", "https://")):
                normalized_base = "https://" + normalized_base
            self._client = OpenAI(
                api_key=sanitized_key,
                base_url=normalized_base,
                timeout=timeout_seconds,
                max_retries=max_retries,
            )
        else:
            self._client = OpenAI(
                api_key=sanitized_key, timeout=timeout_seconds, max_retries=max_retries
            )

    # ------------------------- Управление моделью -------------------------
    def set_model(self, model: str) -> None:
        """Задать модель на лету (например, при смене жанра)."""
        self._model = (model or "").strip()

    # ------------------------- Публичные методы -------------------------
    def generate_scene(
        self,
        *,
        messages: Messages,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        top_p: Optional[float] = None,
    ) -> str:
        return self._complete(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
        )

    def update_canon(
        self,
        *,
        messages: Messages,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        top_p: Optional[float] = None,
    ) -> str:
        return self._complete(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
        )

    # ---------------------------- Внутреннее ----------------------------
    def _complete(
        self,
        *,
        messages: Messages,
        temperature: Optional[float],
        max_tokens: Optional[int],
        top_p: Optional[float],
    ) -> str:
        try:
            if self._logger.isEnabledFor(logging.INFO):
                self._logger.info(
                    "OpenAI API request | model=%s | temp=%s | "
                    "max_tokens=%s | top_p=%s",
                    self._model,
                    temperature,
                    max_tokens,
                    top_p,
                )

            resp = self._client.chat.completions.create(
                model=self._model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p,
                stream=self._stream,
            )

            # Детальное логирование ответа для диагностики
            if self._logger.isEnabledFor(logging.DEBUG):
                self._logger.debug("Full API response: %s", resp)
                self._logger.debug("Choices: %s", resp.choices)  # type: ignore[union-attr]
                if resp.choices:  # type: ignore[union-attr]
                    self._logger.debug("First choice: %s", resp.choices[0])  # type: ignore[union-attr]
                    self._logger.debug("Message: %s", resp.choices[0].message)  # type: ignore[union-attr]
                    self._logger.debug("Content: %s", resp.choices[0].message.content)  # type: ignore[union-attr]

            # Стриминг выключен — возвращаем первый choice
            message = resp.choices[0].message  # type: ignore[union-attr]
            content: str = message.content or ""

            if self._logger.isEnabledFor(logging.INFO):
                preview = content[:100] if content else "EMPTY"
                self._logger.info(
                    "OpenAI response | len=%s | content_preview=%s",
                    len(content),
                    preview,
                )

            # Проверяем на пустой ответ и делаем повторный запрос
            if not content.strip():
                self._logger.warning(
                    "Empty response received, retrying with different parameters"
                )
                # Повторный запрос с другими параметрами
                resp = self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=0.8,  # Более высокая температура
                    max_tokens=max_tokens or 1000,
                    top_p=0.95,
                    stream=self._stream,
                )
                retry_message = resp.choices[0].message  # type: ignore[union-attr]
                content = retry_message.content or ""

                if self._logger.isEnabledFor(logging.INFO):
                    self._logger.info("OpenAI retry response | len=%s", len(content))

            return content
        except Exception as exc:  # узконаправленные исключения могут меняться в SDK
            self._logger.error("OpenAI error: %s", exc)
            raise AIProviderError(str(exc)) from exc
