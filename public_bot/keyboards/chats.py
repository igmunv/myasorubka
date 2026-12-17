from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup
import math
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder, InlineKeyboardMarkup, InlineKeyboardButton

from shared.db.models.chat import ChatCategory, ActivityLevels


def get_chats_view_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text="🔍 Найти чат", callback_data="chats:find")
    builder.button(text="💬 Все чаты", callback_data="chats:all")
    builder.button(text="🎲 Великий рандом", callback_data="chats:random")
    builder.button(text="🗂️ Назад в каталог", callback_data="back_to_catalog")

    builder.adjust(1)

    return builder.as_markup()


class RandomChat(CallbackData, prefix="random_chat"):
    chat_id: int


def get_random_chat_keyboard(
    chat_id: int,
    chat_link: str,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🔗 Перейти в чат",
        url=chat_link
    )

    builder.button(
        text="🎲 Крутить ещё",
        callback_data=RandomChat(chat_id=chat_id).pack()
    )

    builder.button(
        text="💬 В меню чатов",
        callback_data="catalog:chats"
    )

    builder.adjust(1)

    return builder.as_markup()


def add_cancel_button(builder: InlineKeyboardBuilder):
    builder.row(
        InlineKeyboardButton(
            text="↩️ Отменить поиск",
            callback_data="chats:find:cancel"
        )
    )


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
            text="🤷 Неважно",
            callback_data="chats:find:category:all"
        )
    )

    nav_buttons = []

    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text="◀️",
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
                text="▶️",
                callback_data=ChatCategoryPagination(page=page + 1).pack()
            )
        )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text="⛔️", callback_data="noop")
        )

    builder.row(*nav_buttons)

    add_cancel_button(builder)

    return builder.as_markup()


def get_chat_self_promo_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text="✅ Да", callback_data="chats:find:promo:yes")
    builder.button(text="❌ Нет", callback_data="chats:find:promo:no")

    builder.adjust(2)

    add_cancel_button(builder)

    return builder.as_markup()


def get_chat_member_count_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    options = [
        ("100+", 100),
        ("500+", 500),
        ("1 000+", 1000),
        ("5 000+", 5000),
        ("🤷 Неважно", 0),
    ]

    for label, count in options:
        builder.button(
            text=label,
            callback_data=f"chats:find:members:{count}"
        )

    builder.adjust(2, 2, 1)

    add_cancel_button(builder)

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
        text="🤷 Неважно",
        callback_data="chats:find:activity:any"
    )

    builder.adjust(1)

    add_cancel_button(builder)

    return builder.as_markup()



class ChatPage(CallbackData, prefix="chat_page"):
    page: int = 0
    category: int | None = None
    promo: str = "any"
    members: int = 0
    activity: str = "any"


def get_catalog_chats_keyboard(
    current_index: int,
    total_count: int,
    chat_link: str,
    page: ChatPage,
) -> InlineKeyboardMarkup:
    """Генерирует клавиатуру для просмотра чатов в каталоге."""
    builder = InlineKeyboardBuilder()

    can_navigate = total_count > 1

    prev_index = (current_index - 1) % total_count
    next_index = (current_index + 1) % total_count

    builder.row(
        InlineKeyboardButton(
            text="🔗 Перейти в чат",
            url=chat_link
        )
    )

    builder.row(
        InlineKeyboardButton(
            text="◀️" if can_navigate else "⛔️",
            callback_data=page.model_copy(
                update={"page": prev_index}
            ).pack() if can_navigate else "chats:current",
        ),
        InlineKeyboardButton(
            text=f"{current_index + 1}/{total_count}",
            callback_data="chats:current"
        ),
        InlineKeyboardButton(
            text="▶️" if can_navigate else "⛔️",
            callback_data=page.model_copy(
                update={"page": next_index}
            ).pack() if can_navigate else "chats:current",
        ),
    )

    builder.row(
        InlineKeyboardButton(
            text="💬 В меню чатов",
            callback_data="catalog:chats",
        )
    )

    return builder.as_markup()