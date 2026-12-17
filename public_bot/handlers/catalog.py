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

import texts.catalog as txt


catalog_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


catalog_router.message.filter(IsAllowedUser())
catalog_router.callback_query.filter(IsAllowedUser())


@catalog_router.message(StateFilter(None), F.text == "🗂️ Каталог")
async def cmd_catalog(message: Message, state: FSMContext, db_session: AsyncSession, user: User):
    await message.answer(
        text=txt.MAIN_CATALOG_USER_TEXT if user.role == UserRole.USER else txt.MAIN_CATALOG_DEVELOPER_TEXT,
        reply_markup=get_catalog_keyboard(user.role),
        disable_web_page_preview=True
    )


@catalog_router.callback_query(StateFilter(None), F.data == "back_to_catalog")
async def handler_catalog(callback: types.CallbackQuery,  state: FSMContext, db_session: AsyncSession, user: User):
    await callback.message.edit_text(
        text=txt.MAIN_CATALOG_USER_TEXT if user.role == UserRole.USER else txt.MAIN_CATALOG_DEVELOPER_TEXT,
        reply_markup=get_catalog_keyboard(user.role),
        disable_web_page_preview=True
    )


@catalog_router.callback_query(StateFilter(None), F.data == "catalog:hall_of_fame")
async def cmd_hof(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    winners = await get_battle_winners(db_session)
        
    if not winners:
        await callback.answer(txt.HALL_OF_FAME_EMPTY, show_alert=False)
        return
        
    current_index = 0
    current_project = winners[current_index]
    
    text = txt.hall_of_fame_project(current_project.project)
    keyboard = get_halloffame_keyboard(current_index, len(winners))
    
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )


@catalog_router.callback_query(F.data == "hall_of_fame:current")
async def process_hall_of_fame_current(callback: types.CallbackQuery):
    await callback.answer()


@catalog_router.callback_query(HallOfFamePaginationCallback.filter())
async def process_hof_pagination(callback: types.CallbackQuery, callback_data: HallOfFamePaginationCallback, db_session: AsyncSession):
    target_index = callback_data.index
    
    projects = await get_battle_winners(db_session)
    
    if not projects:
        await callback.answer(txt.HALL_OF_FAME_EMPTY, show_alert=False)
        return

    if target_index >= len(projects):
        target_index = 0
        
    current_project = projects[target_index]
    
    text = txt.hall_of_fame_project(current_project.project)
    keyboard = get_halloffame_keyboard(target_index, len(projects))
    
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )


@catalog_router.callback_query(StateFilter(None), F.data == "catalog:projects")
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


@catalog_router.callback_query(F.data == "projects:current")
async def process_projects_current(callback: types.CallbackQuery):
    await callback.answer()


@catalog_router.callback_query(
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