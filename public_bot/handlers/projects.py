from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_main_keyboard_by_user_role, get_halloffame_keyboard, get_catalog_keyboard, get_catalog_projects_keyboard
from shared.keyboards import HallOfFamePaginationCallback, CatalogProjectsPaginationCallback

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.battle import BattleWinner
from shared.db.models.project import Project

from shared.db.requests.battle import get_battle_winners
from shared.db.requests.project import get_projects_count, get_projects

import texts.projects as txt


projects_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


projects_router.message.filter(IsAllowedUser())
projects_router.callback_query.filter(IsAllowedUser())


@projects_router.callback_query(StateFilter(None), F.data == "catalog:projects")
async def cmd_projects(
    callback: types.CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession
):

    total = await get_projects_count(db_session)

    if total == 0:
        await callback.answer(txt.PROJECTS_EMPTY)
        return

    current_index = 0

    projects = await get_projects(
        db_session,
        offset=current_index,
        limit=1
    )

    current_project = projects[0]

    text = txt.project_info(current_project)
    keyboard = get_catalog_projects_keyboard(current_index, total)

    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        disable_web_page_preview=True
    )


@projects_router.callback_query(F.data == "projects:current")
async def process_projects_current(callback: types.CallbackQuery):
    await callback.answer()


@projects_router.callback_query(
    CatalogProjectsPaginationCallback.filter()
)
async def process_projects_pagination(
    callback: types.CallbackQuery,
    callback_data: CatalogProjectsPaginationCallback,
    db_session: AsyncSession
):

    total = await get_projects_count(db_session)

    if total == 0:
        await callback.answer(txt.PROJECTS_EMPTY)
        return

    target_index = callback_data.index

    if target_index >= total:
        target_index = 0

    if target_index < 0:
        target_index = total - 1

    projects = await get_projects(
        db_session,
        offset=target_index,
        limit=1
    )

    if not projects:
        await callback.answer(txt.PROJECTS_EMPTY)
        return

    current_project = projects[0]

    text = txt.project_info(current_project)
    keyboard = get_catalog_projects_keyboard(target_index, total)

    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        disable_web_page_preview=True
    )

    await callback.answer()