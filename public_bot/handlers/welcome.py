from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_main_developer_keyboard, get_select_role_keyboard, get_main_user_keyboard, get_go_keyboard
from shared.keyboards import HallOfFamePaginationCallback

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.battle import BattleWinner

from shared.db.requests.battle import get_battle_winners
from shared.db.requests.user import update_user_role

from states import RoleSelectState

import html

import texts.welcome as txt


welcome_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role == UserRole.NEW


welcome_router.message.filter(IsAllowedUser())
welcome_router.callback_query.filter(IsAllowedUser())


@welcome_router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_session: AsyncSession, user: User):
    await state.clear()
    await message.answer(txt.WELCOME_TEXT, reply_markup=get_go_keyboard())


@welcome_router.callback_query(StateFilter(None), F.data == "go")
async def process_welcome_go(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await state.set_state(RoleSelectState.waiting_for_select)
    await callback.message.delete()
    await callback.message.answer(txt.SELECT_ROLE, reply_markup=get_select_role_keyboard())
    await callback.answer()


@welcome_router.callback_query(RoleSelectState.waiting_for_select, F.data == "role:developer")
async def process_selected_role_developer(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    await state.clear()
    await update_user_role(db_session, user, UserRole.DEVELOPER)
    await callback.message.answer(txt.SELECTED_ROLE, reply_markup=get_main_developer_keyboard())
    await callback.answer()


@welcome_router.callback_query(RoleSelectState.waiting_for_select, F.data == "role:user")
async def process_selected_role_user(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    await state.clear()
    await update_user_role(db_session, user, UserRole.USER)
    await callback.message.answer(txt.SELECTED_ROLE, reply_markup=get_main_user_keyboard())
    await callback.answer()


@welcome_router.message(RoleSelectState.waiting_for_select)
async def catch_all_messages(message: Message) -> None:
    await message.answer(txt.SELECT_ROLE, reply_markup=get_select_role_keyboard())


@welcome_router.message()
async def catch_all_messages(message: Message) -> None:
    await message.answer(txt.WELCOME_TEXT, reply_markup=get_go_keyboard())


@welcome_router.callback_query()
async def catch_all_callbacks(callback: types.CallbackQuery) -> None:
    await callback.answer(txt.FALLBACK_CALLBACK_BUTTONS, show_alert=False)