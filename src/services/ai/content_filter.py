"""
Простой контент‑фильтр для базовой модерации текста.

Категории: NSFW, графическое насилие, политическая агитация, PII.
Фильтр эвристический (по ключевым словам), предназначен для MVP.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


class ContentPolicyError(ValueError):
    """Нарушение политик контента."""


@dataclass(frozen=True)
class FilterResult:
    allowed: bool
    reason: Optional[str] = None


class ContentFilter:
    """Минимальный эвристический фильтр контента."""

    # Наборы паттернов для простых проверок (RU/EN базово)
    NSFW_PATTERNS = [
        r"\b(порно|эротик|porn|nsfw)\b",
    ]
    VIOLENCE_PATTERNS = [
        r"\b(жесток|расчлен|кровищ|gore|dismember)\b",
    ]
    POLITICS_PATTERNS = [
        r"\b(агитир|голосуй|vote for|campaign)\b",
    ]
    PII_PATTERNS = [
        r"\b(паспорт|snils|ssn|credit card|номер карты)\b",
    ]

    def __init__(self) -> None:
        self._compiled = [
            (
                "NSFW",
                [re.compile(pat, flags=re.IGNORECASE) for pat in self.NSFW_PATTERNS],
            ),
            (
                "VIOLENCE",
                [
                    re.compile(pat, flags=re.IGNORECASE)
                    for pat in self.VIOLENCE_PATTERNS
                ],
            ),
            (
                "POLITICS",
                [
                    re.compile(pat, flags=re.IGNORECASE)
                    for pat in self.POLITICS_PATTERNS
                ],
            ),
            (
                "PII",
                [re.compile(pat, flags=re.IGNORECASE) for pat in self.PII_PATTERNS],
            ),
        ]

    def check_text(self, text: str) -> FilterResult:
        """Проверить текст на нарушения. Возвращает FilterResult."""

        normalized = (text or "").strip()
        if not normalized:
            return FilterResult(allowed=True)

        for label, patterns in self._compiled:
            for pat in patterns:
                if pat.search(normalized):
                    return FilterResult(allowed=False, reason=label)

        return FilterResult(allowed=True)
