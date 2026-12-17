from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from states import ChatsFindState

from shared.keyboards import get_chats_view_keyboard

from keyboards.chats import get_chat_categories_keyboard, get_chat_member_count_keyboard, get_chat_activity_keyboard, get_chat_self_promo_keyboard
from keyboards.chats import ChatCategoryPagination, ChatCategorySelect

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.battle import BattleWinner
from shared.db.models.project import Project
from shared.db.models.chat import ChatCategory, Chat

from shared.db.requests.battle import get_battle_winners
from shared.db.requests.project import get_projects_count, get_projects
from shared.db.requests.chat import get_all_chat_categories,find_chats

import texts.chats as txt


chats_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role == UserRole.DEVELOPER


chats_router.message.filter(IsAllowedUser())
chats_router.callback_query.filter(IsAllowedUser())


@chats_router.callback_query(StateFilter(None), F.data == "catalog:chats")
async def cmd_chats(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await callback.message.edit_text(
        text=txt.SELECT_CHATS_VIEW,
        reply_markup=get_chats_view_keyboard(),
        disable_web_page_preview=True
    )


@chats_router.callback_query(StateFilter(None), F.data == "chats:find")
async def cmd_find(
    callback: types.CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession
):
    categories = await get_all_chat_categories(session=db_session)

    keyboard = get_chat_categories_keyboard(
        categories=categories,
        page=0,
        items_per_page=5
    )

    await state.clear()
    await state.set_state(ChatsFindState.waiting_for_select_category)

    await callback.message.edit_text(
        text=txt.FIND_CHAT_SELECT_CATEGORY,
        reply_markup=keyboard
    )

    await callback.answer()


@chats_router.callback_query(
    ChatCategoryPagination.filter(),
    ChatsFindState.waiting_for_select_category
)
async def process_chat_category_pagination(
    callback: types.CallbackQuery,
    callback_data: ChatCategoryPagination,
    db_session: AsyncSession
):
    categories = await get_all_chat_categories(session=db_session)

    keyboard = get_chat_categories_keyboard(
        categories=categories,
        page=callback_data.page,
        items_per_page=5
    )

    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()


@chats_router.callback_query(
    ChatsFindState.waiting_for_select_category,
    ChatCategorySelect.filter()
)
async def process_find_category(
    callback: types.CallbackQuery,
    callback_data: ChatCategorySelect,
    state: FSMContext,
    db_session: AsyncSession
):
    category = await db_session.get(ChatCategory, callback_data.id)

    if category is None:
        await callback.answer("Категория не найдена", show_alert=True)
        return

    await state.update_data(
        category_id=category.id,
        category_name=category.name
    )

    await state.set_state(ChatsFindState.waiting_for_self_promo_allowed)

    await callback.message.edit_text(
        text=txt.FIND_CHAT_SELF_PROMO_ALLOWED,
        reply_markup=get_chat_self_promo_keyboard()
    )

    await callback.answer()


@chats_router.callback_query(
    ChatsFindState.waiting_for_self_promo_allowed,
    F.data.startswith("chats:find:promo:")
)
async def process_find_self_promo(
    callback: types.CallbackQuery,
    state: FSMContext
):
    choice = callback.data.rsplit(":", 1)[-1]

    promo_values = {
        "yes": True,
        "no": False,
        "any": None,
    }

    await state.update_data(
        self_promo_allowed=promo_values[choice]
    )
    await state.set_state(ChatsFindState.waiting_for_member_count)

    await callback.message.edit_text(
        text=txt.FIND_CHAT_MEMBER_COUNT,
        reply_markup=get_chat_member_count_keyboard()
    )
    await callback.answer()


@chats_router.callback_query(
    ChatsFindState.waiting_for_member_count,
    F.data.startswith("chats:find:members:")
)
async def process_find_member_count(
    callback: types.CallbackQuery,
    state: FSMContext
):
    member_count = int(callback.data.rsplit(":", 1)[-1])

    await state.update_data(
        min_members=member_count if member_count > 0 else None
    )
    await state.set_state(ChatsFindState.waiting_for_activity)

    await callback.message.edit_text(
        text=txt.FIND_CHAT_ACTIVITY,
        reply_markup=get_chat_activity_keyboard()
    )
    await callback.answer()


@chats_router.callback_query(
    ChatsFindState.waiting_for_activity,
    F.data.startswith("chats:find:activity:")
)
async def process_find_activity(
    callback: types.CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession
):
    activity = callback.data.rsplit(":", 1)[-1]

    await state.update_data(
        activity=None if activity == "any" else activity
    )

    filters = await state.get_data()

    chats = await find_chats(
        session=db_session,
        category_id=filters["category_id"],
        self_promo_allowed=filters["self_promo_allowed"],
        min_members=filters["min_members"],
        activity=filters["activity"],
    )

    await state.clear()

    if not chats:
        await callback.message.edit_text(
            "😕 По заданным критериям чатов не найдено.\n\n"
            "Попробуй изменить условия поиска.",
            reply_markup=None
        )
    else:
        await callback.message.edit_text(
            f"🔎 Найдено чатов: {len(chats)}",
            reply_markup=None
        )

        # Здесь следующим шагом подключим показ карточек чатов.

    await callback.answer()







@chats_router.callback_query(StateFilter(None), F.data == "chats:all")
async def cmd_all(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await callback.message.edit_text(
        text=txt.SELECT_CHATS_VIEW,
        reply_markup=get_chats_view_keyboard(),
        disable_web_page_preview=True
    )
