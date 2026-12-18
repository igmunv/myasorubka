from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from texts import catalog as txt
from texts import common


def get_battles_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру раздела батлов."""

    builder = InlineKeyboardBuilder()

    builder.button(
        text=txt.BTN_OPEN_BATTLES,
        url=txt.BATTLES_URL,
    )

    builder.button(
        text=txt.BTN_HALL_OF_FAME,
        callback_data="catalog:hall_of_fame",
    )

    builder.button(
        text=common.BTN_BACK_TO_CATALOG,
        callback_data="back_to_catalog",
    )

    builder.adjust(1)

    return builder.as_markup()


from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.db.models.partner import Partner

import texts.catalog as txt
import texts.common as common


def get_partners_keyboard(
    partners: list[Partner],
) -> InlineKeyboardMarkup:
    """Формирует список партнёров со ссылками на их ресурсы."""

    builder = InlineKeyboardBuilder()

    # Каждый партнёр располагается на отдельной строке.
    for partner in partners:
        builder.button(
            text=partner.name,
            url=partner.url,
        )

    builder.button(
        text=txt.BTN_BECOME_PARTNER,
        url=txt.PARTNERSHIP_URL,
    )

    builder.button(
        text=common.BTN_BACK_TO_CATALOG,
        callback_data="back_to_catalog",
    )

    builder.adjust(1)

    return builder.as_markup()