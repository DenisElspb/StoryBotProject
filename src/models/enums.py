"""Перечисления для доменной модели."""

from __future__ import annotations

from enum import Enum


class StoryStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class StepType(str, Enum):
    AI_CONTINUATION = "ai_continuation"
    USER_IDEA_PRIVATE = "user_idea_private"
