from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import Filter

from manager_bot.keyboards import get_main_keyboard_by_user_role

from shared.config import config

from sqlalchemy.ext.asyncio import AsyncSession

import battle

general_router = Router()

ADMIN_ID = config.admin_user_tg_id

class IsAllowedUser(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.from_user.id == ADMIN_ID

general_router.message.filter(IsAllowedUser())


@general_router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):

    await state.clear()
            
    await message.answer(f"С возвращением!", reply_markup=get_main_keyboard_by_user_role())


@general_router.message(F.text == "Новый Батл")
async def handle_new_battle_button(message: Message, state: FSMContext, db_session: AsyncSession) -> None:
    await message.answer(f"Создаю...")

    await battle.publish(db_session)


@general_router.message(F.text == "Закончить Батл")
async def handle_end_battle_button(message: Message, state: FSMContext, db_session: AsyncSession) -> None:
    await message.answer(f"Заканчиваю...")

    await battle.public_result(db_session)