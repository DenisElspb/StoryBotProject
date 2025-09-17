"""Простая служба дебаунса с in-memory хранилищем.

Для production можно заменить на БД/кэш (Redis) без изменения интерфейса.
"""

from __future__ import annotations

from time import monotonic
from typing import Dict


class DebounceService:
    def __init__(self) -> None:
        self._ts: Dict[str, float] = {}

    def allow(self, key: str, *, min_interval_seconds: float) -> bool:
        now = monotonic()
        last = self._ts.get(key, 0.0)
        if now - last < min_interval_seconds:
            return False
        self._ts[key] = now
        return True


# Глобальный синглтон для простоты использования из хендлеров
debounce_singleton = DebounceService()


