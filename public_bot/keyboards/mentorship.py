from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from texts import common
from texts import mentorship as txt


def get_mentorship_keyboard(
    is_joined: bool,
) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру Мясного цеха."""

    builder = InlineKeyboardBuilder()

    # Отображаем кнопку в зависимости от наличия записи.
    if is_joined:
        builder.button(
            text=txt.BTN_ALREADY_JOINED,
            callback_data="mentorship:joined",
        )
    else:
        builder.button(
            text=txt.BTN_JOIN_WAITLIST,
            callback_data="mentorship:join",
        )

    builder.button(
        text=common.BTN_BACK_TO_CATALOG,
        callback_data="back_to_catalog",
    )

    builder.adjust(1)

    return builder.as_markup()