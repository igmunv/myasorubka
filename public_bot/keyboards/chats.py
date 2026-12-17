from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup
import math
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder, InlineKeyboardMarkup, InlineKeyboardButton

from shared.db.models.chat import ChatCategory, ActivityLevels


class ChatCategoryPagination(CallbackData, prefix="chat_cat_page"):
    page: int


class ChatCategorySelect(CallbackData, prefix="chat_cat_select"):
    id: int


def get_chat_categories_keyboard(
    categories: list[ChatCategory],
    page: int = 0,
    items_per_page: int = 5
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    total_items = len(categories)
    total_pages = math.ceil(total_items / items_per_page) if total_items else 1

    page = max(0, min(page, total_pages - 1))

    start_offset = page * items_per_page
    page_categories = categories[start_offset:start_offset + items_per_page]

    for category in page_categories:
        builder.button(
            text=category.name,
            callback_data=ChatCategorySelect(id=category.id).pack()
        )

    builder.adjust(1)

    builder.row(
        InlineKeyboardButton(
            text="🌐 Все категории",
            callback_data="chats:find:category:all"
        )
    )

    nav_buttons = []

    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data=ChatCategoryPagination(page=page - 1).pack()
            )
        )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text="⛔️", callback_data="noop")
        )

    nav_buttons.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total_pages}",
            callback_data="noop"
        )
    )

    if page < total_pages - 1:
        nav_buttons.append(
            InlineKeyboardButton(
                text="Вперед ➡️",
                callback_data=ChatCategoryPagination(page=page + 1).pack()
            )
        )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text="⛔️", callback_data="noop")
        )

    builder.row(*nav_buttons)

    return builder.as_markup()


def get_chat_self_promo_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text="✅ Да", callback_data="chats:find:promo:yes")
    builder.button(text="❌ Нет", callback_data="chats:find:promo:no")
    builder.button(text="🤷 Неважно", callback_data="chats:find:promo:any")

    builder.adjust(1)
    return builder.as_markup()


def get_chat_member_count_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    options = [
        ("Неважно", 0),
        ("100+", 100),
        ("500+", 500),
        ("1 000+", 1000),
        ("5 000+", 5000),
        ("10 000+", 10000),
    ]

    for label, count in options:
        builder.button(
            text=label,
            callback_data=f"chats:find:members:{count}"
        )

    builder.adjust(2)
    return builder.as_markup()


def get_chat_activity_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🔥 Высокая",
        callback_data=f"chats:find:activity:{ActivityLevels.HIGH.value}"
    )
    builder.button(
        text="⚡ Средняя",
        callback_data=f"chats:find:activity:{ActivityLevels.MEDIUM.value}"
    )
    builder.button(
        text="💤 Низкая",
        callback_data=f"chats:find:activity:{ActivityLevels.LOW.value}"
    )
    builder.button(
        text="Неважно",
        callback_data="chats:find:activity:any"
    )

    builder.adjust(1)
    return builder.as_markup()