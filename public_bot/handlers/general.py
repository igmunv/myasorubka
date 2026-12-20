import texts.common as common

from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_main_keyboard_by_user_role, get_main_keyboard

from shared.db.models.user import User, UserStatus, UserRole

from contextlib import suppress
from aiogram.exceptions import TelegramBadRequest


general_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


general_router.message.filter(IsAllowedUser())
general_router.callback_query.filter(IsAllowedUser())


@general_router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_session: AsyncSession, user: User):

    await state.clear()
        
    if user.status == UserStatus.NEW:
        await message.answer(common.WELCOME_BACK, reply_markup=get_main_keyboard_by_user_role(user))

    else:
        await message.answer(common.WELCOME_BACK_NAMED.format(name=user.name), reply_markup=get_main_keyboard_by_user_role(user))


@general_router.message(F.text == common.BTN_CANCEL)
async def cancel(
    message: Message,
    state: FSMContext,
    user: User
):
    current_state = await state.get_state()

    await state.clear()

    if current_state:
        text = common.CANCELLED
    else:
        text = common.MAIN_MENU

    await message.answer(
        text,
        reply_markup=get_main_keyboard(user.role)
    )


@general_router.callback_query(F.data == "dismiss_message")
async def dismiss_message(callback: types.CallbackQuery):
    await callback.answer()

    with suppress(TelegramBadRequest):
        await callback.message.delete()


@general_router.callback_query(F.data == "noop")
async def process_noop(callback: types.CallbackQuery):
    await callback.answer()