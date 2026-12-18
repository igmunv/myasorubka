import texts.chats as txt
import texts.common as common

from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup
import math
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder, InlineKeyboardMarkup, InlineKeyboardButton

from shared.db.models.chat import ChatCategory, ActivityLevels


def get_chats_view_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text=txt.BTN_FIND_CHAT, callback_data="chats:find")
    builder.button(text=txt.BTN_ALL_CHATS, callback_data="chats:all")
    builder.button(text=common.BTN_RANDOM, callback_data="chats:random")
    builder.button(text=common.BTN_BACK_TO_CATALOG, callback_data="back_to_catalog")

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
        text=txt.BTN_OPEN_CHAT,
        url=chat_link
    )

    builder.button(
        text=common.BTN_SPIN,
        callback_data=RandomChat(chat_id=chat_id).pack()
    )

    builder.button(
        text=txt.BTN_CHATS_MENU,
        callback_data="catalog:chats"
    )

    builder.adjust(1)

    return builder.as_markup()


def add_cancel_button(builder: InlineKeyboardBuilder):
    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_CANCEL_SEARCH,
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
            text=common.BTN_ANY,
            callback_data="chats:find:category:all"
        )
    )

    nav_buttons = []

    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text=common.BTN_PREVIOUS,
                callback_data=ChatCategoryPagination(page=page - 1).pack()
            )
        )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text=common.BTN_DISABLED, callback_data="noop")
        )

    nav_buttons.append(
        InlineKeyboardButton(
            text=common.PAGE_COUNTER.format(current=page + 1, total=total_pages),
            callback_data="noop"
        )
    )

    if page < total_pages - 1:
        nav_buttons.append(
            InlineKeyboardButton(
                text=common.BTN_NEXT,
                callback_data=ChatCategoryPagination(page=page + 1).pack()
            )
        )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text=common.BTN_DISABLED, callback_data="noop")
        )

    builder.row(*nav_buttons)

    add_cancel_button(builder)

    return builder.as_markup()


def get_chat_self_promo_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text=common.BTN_YES, callback_data="chats:find:promo:yes")
    builder.button(text=common.BTN_NO, callback_data="chats:find:promo:no")

    builder.adjust(2)

    add_cancel_button(builder)

    return builder.as_markup()


def get_chat_member_count_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    options = [
        (txt.BTN_MEMBERS_100, 100),
        (txt.BTN_MEMBERS_500, 500),
        (txt.BTN_MEMBERS_1000, 1000),
        (txt.BTN_MEMBERS_5000, 5000),
        (common.BTN_ANY, 0),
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
        text=txt.BTN_HIGH,
        callback_data=f"chats:find:activity:{ActivityLevels.HIGH.value}"
    )
    builder.button(
        text=txt.BTN_MEDIUM,
        callback_data=f"chats:find:activity:{ActivityLevels.MEDIUM.value}"
    )
    builder.button(
        text=txt.BTN_LOW,
        callback_data=f"chats:find:activity:{ActivityLevels.LOW.value}"
    )
    builder.button(
        text=common.BTN_ANY,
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
            text=txt.BTN_OPEN_CHAT,
            url=chat_link
        )
    )

    builder.row(
        InlineKeyboardButton(
            text=common.BTN_PREVIOUS if can_navigate else common.BTN_DISABLED,
            callback_data=page.model_copy(
                update={"page": prev_index}
            ).pack() if can_navigate else "chats:current",
        ),
        InlineKeyboardButton(
            text=common.PAGE_COUNTER.format(current=current_index + 1, total=total_count),
            callback_data="chats:current"
        ),
        InlineKeyboardButton(
            text=common.BTN_NEXT if can_navigate else common.BTN_DISABLED,
            callback_data=page.model_copy(
                update={"page": next_index}
            ).pack() if can_navigate else "chats:current",
        ),
    )

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_CHATS_MENU,
            callback_data="catalog:chats",
        )
    )

    return builder.as_markup()