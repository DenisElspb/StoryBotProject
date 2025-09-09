"""
Мок‑провайдер для локальных smoke‑тестов без внешнего API.
"""

from __future__ import annotations

from .base import AIProvider, Messages


class MockProvider(AIProvider):
    def generate_scene(
        self,
        *,
        messages: Messages,
        temperature: float | None = None,
        max_tokens: int | None = None,
        top_p: float | None = None,
    ) -> str:
        content: str = next(
            (m["content"] for m in messages if m.get("role") == "user"),
            "",
        )
        return (
            "[MOCK_SCENE] Это заглушка сцены для smoke-теста. "
            "Исходные данные усечены ниже:\n\n" + content[:400]
        )

    def update_canon(
        self,
        *,
        messages: Messages,
        temperature: float | None = None,
        max_tokens: int | None = None,
        top_p: float | None = None,
    ) -> str:
        content: str = next(
            (m["content"] for m in messages if m.get("role") == "user"),
            "",
        )
        return (
            "[MOCK_CANON] Это заглушка обновления канона для smoke-теста. "
            "Вход усечён ниже:\n\n" + content[:400]
        )
