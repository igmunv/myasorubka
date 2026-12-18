import texts.common as common

from aiogram import Router, F, types
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from states import RegistrationState

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_settings_keyboard, get_main_keyboard
from shared.keyboards import ProjectPaginationCallback

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.project import ProjectStatus, Project, Category, SubCategory
from shared.db.models.moderation import RegistrationModeration, ProjectsModeration
from shared.db.requests.project import get_user_projects

import texts.settings as txt

import html


settings_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


settings_router.message.filter(IsAllowedUser())
settings_router.callback_query.filter(IsAllowedUser())


@settings_router.message(StateFilter(None), F.text == common.BTN_SETTINGS)
async def cmd_settings(message: Message, state: FSMContext, db_session: AsyncSession, user: User):
    text = txt.DEVELOPER_SETTINGS_MAIN if user.role == UserRole.DEVELOPER else txt.USER_SETTINGS_MAIN
    await message.answer(text, reply_markup=get_settings_keyboard(user.role))


@settings_router.callback_query(StateFilter(None), F.data == "settings:change_role")
async def handler_change_role(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    user.role = UserRole.DEVELOPER if user.role == UserRole.USER else UserRole.USER
    await db_session.commit()
    text = txt.ROLE_CHANGED_DEVELOPER if user.role == UserRole.DEVELOPER else txt.ROLE_CHANGED_USER
    await callback.message.delete()
    await callback.message.answer(text, reply_markup=get_main_keyboard(user.role))


@settings_router.callback_query(StateFilter(None), F.data == "profile:settings")
async def handler_settings(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    text = txt.DEVELOPER_SETTINGS_MAIN if user.role == UserRole.DEVELOPER else txt.USER_SETTINGS_MAIN
    await callback.message.edit_text(text, reply_markup=get_settings_keyboard(user.role, is_profile=True))