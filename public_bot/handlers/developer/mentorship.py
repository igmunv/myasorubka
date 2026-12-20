from contextlib import suppress

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Filter, StateFilter
from aiogram.types import CallbackQuery
from aiogram.types import InputMediaPhoto

from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.user import User, UserRole

from shared.db.requests.mentorship import (
    is_user_in_waitlist,
    join_waitlist,
)

from keyboards.mentorship import (
    get_mentorship_keyboard,
    get_results_keyboard,
)
from texts import mentorship as txt
from shared.config import config


mentorship_router = Router()


PHOTO_IDS = config.mentorship_photo_ids


class IsAllowedUser(Filter):
    """Разрешает доступ пользователям, выбравшим роль."""

    async def __call__(
        self,
        callback: CallbackQuery,
        user: User,
    ) -> bool:
        return user.role == UserRole.DEVELOPER


mentorship_router.callback_query.filter(
    IsAllowedUser(),
    StateFilter(None),
)


@mentorship_router.callback_query(
    F.data == "catalog:mentorship"
)
async def show_mentorship(
    callback: CallbackQuery,
    db_session: AsyncSession,
    user: User,
) -> None:
    """Открывает раздел Мясного цеха."""

    is_joined = await is_user_in_waitlist(
        session=db_session,
        user_id=user.id,
    )

    await callback.message.edit_text(
        text=txt.MENTORSHIP_TEXT,
        reply_markup=get_mentorship_keyboard(is_joined),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )

    await callback.answer()


@mentorship_router.callback_query(
    F.data == "mentorship:join"
)
async def process_join_waitlist(
    callback: CallbackQuery,
    db_session: AsyncSession,
    user: User,
) -> None:
    """Записывает пользователя в очередь Мясного цеха."""

    # Сначала сохраняем запись в PostgreSQL.
    is_created = await join_waitlist(
        session=db_session,
        user_id=user.id,
    )

    # Уведомляем пользователя о результате.
    if is_created:
        await callback.answer(
            txt.WAITLIST_SUCCESS,
            show_alert=True,
        )
    else:
        await callback.answer(
            txt.WAITLIST_ALREADY_JOINED,
            show_alert=True,
        )

    # Обновляем кнопку, не изменяя текст сообщения.
    try:
        await callback.message.edit_reply_markup(
            reply_markup=get_mentorship_keyboard(
                is_joined=True,
            ),
        )
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


@mentorship_router.callback_query(
    F.data == "mentorship:joined"
)
async def process_already_joined(
    callback: CallbackQuery,
) -> None:
    """Обрабатывает повторное нажатие после записи."""

    await callback.answer(
        txt.WAITLIST_ALREADY_JOINED,
        show_alert=True,
    )


@mentorship_router.callback_query(
    F.data == "mentorship:results"
)
async def show_mentorship_results(
    callback: CallbackQuery,
) -> None:
    """Открывает карусель фотографий."""

    if not PHOTO_IDS:
        await callback.answer(txt.NO_PHOTOS)
        return

    await callback.answer()

    await callback.message.answer_photo(
        photo=PHOTO_IDS[0],
        reply_markup=get_results_keyboard(
            index=0,
            total=len(PHOTO_IDS),
        ),
    )


@mentorship_router.callback_query(
    F.data.startswith("mentorship:photo:")
)
async def switch_mentorship_photo(
    callback: CallbackQuery,
) -> None:
    """Переключает фотографии без отправки нового сообщения."""

    if not PHOTO_IDS:
        await callback.answer(txt.NO_PHOTOS)
        return

    index = int(callback.data.split(":")[-1]) % len(PHOTO_IDS)

    await callback.answer()

    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(
                media=PHOTO_IDS[index],
            ),
            reply_markup=get_results_keyboard(
                index=index,
                total=len(PHOTO_IDS),
            ),
        )
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


@mentorship_router.callback_query(
    F.data == "mentorship:counter"
)
async def mentorship_photo_counter(
    callback: CallbackQuery,
) -> None:
    """Обрабатывает нажатие на счётчик фотографий."""

    await callback.answer()


@mentorship_router.callback_query(
    F.data == "mentorship:close"
)
async def close_mentorship_results(
    callback: CallbackQuery,
) -> None:
    """Закрывает карусель и удаляет сообщение с фотографией."""

    await callback.answer()

    with suppress(TelegramBadRequest):
        await callback.message.delete()