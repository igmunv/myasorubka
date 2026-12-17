from aiogram import Router, F, types
from aiogram.filters import StateFilter
from shared.keyboards import get_main_keyboard
from shared.db.models.user import User
import texts.fallback as txt


fallback_router = Router()


@fallback_router.callback_query()
async def unknown_callback(callback: types.CallbackQuery):
    await callback.answer(txt.UNKNOWN_CALLBACK, show_alert=True)


@fallback_router.message(StateFilter(None))
async def unknown_message(message: types.Message, user: User):
    await message.answer(
        txt.UNKNOWN_MESSAGE,
        reply_markup=get_main_keyboard(user.role)
    )