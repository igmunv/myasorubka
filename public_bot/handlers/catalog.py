import texts.common as common

from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import HallOfFamePaginationCallback, get_halloffame_keyboard, get_catalog_keyboard

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.battle import BattleWinner
from shared.db.models.project import Project

from shared.db.requests.battle import get_battle_winners
from shared.db.requests.project import get_projects_count, get_projects

import texts.catalog as txt

from keyboards.catalog import get_battles_keyboard, get_partners_keyboard

from shared.db.requests.partner import get_active_partners


catalog_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


catalog_router.message.filter(IsAllowedUser())
catalog_router.callback_query.filter(IsAllowedUser())


@catalog_router.message(StateFilter(None), F.text == common.BTN_CATALOG)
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


@catalog_router.callback_query(
    StateFilter(None),
    F.data == "catalog:battles",
)
async def show_battles(callback: types.CallbackQuery) -> None:
    """Открывает информационный раздел батлов."""

    await callback.message.edit_text(
        text=txt.BATTLES_TEXT,
        reply_markup=get_battles_keyboard(),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )

    await callback.answer()


@catalog_router.callback_query(StateFilter(None), F.data == "catalog:hall_of_fame")
async def cmd_hof(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    winners = await get_battle_winners(db_session)
        
    if not winners:
        await callback.answer(txt.HALL_OF_FAME_EMPTY, show_alert=False)
        return
        
    current_index = 0
    current_project = winners[current_index]
    
    text = txt.hall_of_fame_project(current_project.project)
    keyboard = get_halloffame_keyboard(
        current_index,
        len(winners),
        txt.BTN_BACK_TO_BATTLES,
    )
    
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
    keyboard = get_halloffame_keyboard(
        target_index,
        len(projects),
        txt.BTN_BACK_TO_BATTLES,
    )
    
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )


@catalog_router.callback_query(
    StateFilter(None),
    F.data == "catalog:partners",
)
async def cmd_partners(
    callback: types.CallbackQuery,
    db_session: AsyncSession,
    user: User
) -> None:
    """Открывает раздел партнёров Мясорубки."""

    await callback.answer()

    partners = await get_active_partners(db_session)

    text = txt.PARTNERS_TEXT if user.role == UserRole.USER else f"{txt.PARTNERS_TEXT}{txt.PARTNERS_TEXT_DEV_ADD}"

    await callback.message.edit_text(
        text=text,
        reply_markup=get_partners_keyboard(partners),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )