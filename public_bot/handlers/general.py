from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_main_keyboard_by_user_role

from shared.db.models.user import User, UserStatus, UserRole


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
        await message.answer(f"С возвращением!", reply_markup=get_main_keyboard_by_user_role(user))

    else:
        await message.answer(f"С возвращением, {user.name}!", reply_markup=get_main_keyboard_by_user_role(user))


@general_router.callback_query(F.data == "noop")
async def process_noop(callback: types.CallbackQuery):
    await callback.answer()