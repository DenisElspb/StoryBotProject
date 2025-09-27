"""Фабрики клавиатур (Reply/Inline) для StoryBot.

PEP8 и совместимость с aiogram 3.
"""

from __future__ import annotations

from typing import Optional, Iterable

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from src.services.genre_service import Genre


def kb_private_start() -> ReplyKeyboardMarkup:
    """Клавиатура с единственной кнопкой «Старт» (для первого запуска)."""

    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Старт")]], resize_keyboard=True
    )


def kb_private_main_menu() -> ReplyKeyboardMarkup:
    """Клавиатура главного меню в личном чате."""

    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Идея"), KeyboardButton(text="Очередь")],
            [KeyboardButton(text="Прогресс"), KeyboardButton(text="Канон")],
            [
                KeyboardButton(text="Мои истории"),
                KeyboardButton(text="Выйти из истории"),
            ],
            [KeyboardButton(text="Справка")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выберите действие",
    )


def kb_group_system(
    group_id: int,
    story_id: Optional[int],
    *,
    is_admin: bool,
    join_enabled: bool = True,
) -> InlineKeyboardMarkup:
    """Инлайн‑клавиатура под системными сообщениями в группе.

    Кнопки:
    - «Вступить в историю» (если есть активная история)
    - «Новая история» (только для админов)
    """

    rows: list[list[InlineKeyboardButton]] = []
    # Кнопка «Вступить» только если есть активная история и очередь не заполнена
    if story_id is not None and join_enabled:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Вступить в историю", callback_data=f"join:{story_id}"
                )
            ]
        )
    # Кнопка «Новая история» только если сейчас нет активной истории и отправитель админ
    if story_id is None and is_admin:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Новая история", callback_data=f"newstory:{group_id}"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_admin_skip(story_id: int) -> InlineKeyboardMarkup:
    """Инлайн‑кнопка для админа: «Пропустить текущего»."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏭️ Пропустить текущего", callback_data=f"skip:{story_id}"
                )
            ]
        ]
    )


def kb_private_main_menu_inline() -> InlineKeyboardMarkup:
    """Главное меню в личном чате через InlineKeyboard (всегда видно под сообщением)."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Идея", callback_data="menu:idea"),
                InlineKeyboardButton(text="Очередь", callback_data="menu:queue"),
            ],
            [
                InlineKeyboardButton(text="Прогресс", callback_data="menu:progress"),
                InlineKeyboardButton(text="Канон", callback_data="menu:canon"),
            ],
            [
                InlineKeyboardButton(text="История", callback_data="menu:story"),
                InlineKeyboardButton(text="Мои истории", callback_data="menu:mygames"),
            ],
            [InlineKeyboardButton(text="Выйти из истории", callback_data="menu:leave")],
        ]
    )


def kb_group_genres(group_id: int, genres: Iterable[Genre]) -> InlineKeyboardMarkup:
    """Инлайн‑клавиатура выбора жанра для группы.

    Каждая кнопка: `genre:<group_id>:<genre_name>`
    """

    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []
    for g in genres:
        current_row.append(
            InlineKeyboardButton(
                text=g.display_name_ru(),
                callback_data=f"genre:{group_id}:{g.name}",
            )
        )
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)
