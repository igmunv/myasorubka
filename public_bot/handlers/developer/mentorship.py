from contextlib import suppress

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Filter, StateFilter
from aiogram.types import CallbackQuery

from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.user import User, UserRole

from shared.db.requests.mentorship import (
    is_user_in_waitlist,
    join_waitlist,
)

from keyboards.mentorship import get_mentorship_keyboard
from texts import mentorship as txt


mentorship_router = Router()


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

    await callback.answer("секрет")
    return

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