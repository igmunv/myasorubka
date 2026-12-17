from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Filter, StateFilter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message
)
from contextlib import suppress
from aiogram.exceptions import TelegramBadRequest
from aiogram.dispatcher.event.bases import SkipHandler

from sqlalchemy.ext.asyncio import AsyncSession

import texts.chats as txt

from html import escape

from keyboards.chats import (
    ChatPage,
    get_catalog_chats_keyboard,
    ChatCategoryPagination,
    ChatCategorySelect,
    get_chat_activity_keyboard,
    get_chat_categories_keyboard,
    get_chat_member_count_keyboard,
    get_chat_self_promo_keyboard,
    get_chats_view_keyboard
)

from shared.db.models.chat import ChatCategory
from shared.db.models.user import User, UserRole

from shared.db.requests.chat import (
    find_chats,
    get_all_chat_categories
)

from shared.keyboards import (
    get_main_keyboard
)

from states import ChatsFindState as Search

from keyboards.chats import RandomChat, get_random_chat_keyboard
from shared.db.requests.chat import get_random_chat


chats_router = Router()


PROMO = {
    "yes": True,
    "no": None,
    "any": None
}

ACTIVITY = {
    "high": "высокая",
    "medium": "средняя",
    "low": "низкая"
}

ACTIVITY_EMOJIES = {
    "high": "🔥",
    "medium": "⚡",
    "low": "💤"
}

SEARCH_STEPS = (
    Search.waiting_for_select_category,
    Search.waiting_for_self_promo_allowed,
    Search.waiting_for_member_count,
    Search.waiting_for_activity,
)


# ==================== ФИЛЬТРЫ ====================

class IsAllowedUser(Filter):
    async def __call__(
        self,
        event: Message | CallbackQuery,
        user: User
    ) -> bool:
        return user.role == UserRole.DEVELOPER


chats_router.message.filter(IsAllowedUser())
chats_router.callback_query.filter(IsAllowedUser())


# ==================== МЕНЮ КАТАЛОГА ====================

async def show_menu(
    message: Message,
    user: User,
    notice: str
):
    await message.answer(
        text=notice,
        reply_markup=get_main_keyboard(user.role)
    )

    await message.answer(
        text=txt.SELECT_CHATS_VIEW,
        reply_markup=get_chats_view_keyboard()
    )


@chats_router.callback_query(
    StateFilter(None),
    F.data == "catalog:chats"
)
async def cmd_chats(callback: CallbackQuery):
    await callback.answer()

    await callback.message.edit_text(
        text=txt.SELECT_CHATS_VIEW,
        reply_markup=get_chats_view_keyboard()
    )


# ==================== ОТМЕНА ПОИСКА ====================

@chats_router.callback_query(
    StateFilter(*SEARCH_STEPS),
    F.data == "chats:find:cancel"
)
async def cancel_find_chats(
    callback: CallbackQuery,
    state: FSMContext
):
    await state.clear()

    await callback.answer("Поиск отменён")

    await callback.message.edit_text(
        text=txt.SELECT_CHATS_VIEW,
        reply_markup=get_chats_view_keyboard()
    )


# ==================== НАЧАЛО ПОИСКА ====================


@chats_router.callback_query(
    StateFilter(None),
    F.data == "chats:find"
)
async def cmd_find(
    callback: CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession
):
    await callback.answer()

    categories = await get_all_chat_categories(
        session=db_session
    )

    await state.clear()

    await state.set_state(
        Search.waiting_for_select_category
    )

    await state.update_data(
        search_message_id=callback.message.message_id
    )

    await callback.message.edit_text(
        text=txt.FIND_CHAT_SELECT_CATEGORY,
        reply_markup=get_chat_categories_keyboard(
            categories=categories
        )
    )


# ==================== ПАГИНАЦИЯ КАТЕГОРИЙ ====================

@chats_router.callback_query(
    Search.waiting_for_select_category,
    F.data == "noop"
)
async def noop(callback: CallbackQuery):
    await callback.answer()


@chats_router.callback_query(
    Search.waiting_for_select_category,
    ChatCategoryPagination.filter()
)
async def paginate_categories(
    callback: CallbackQuery,
    callback_data: ChatCategoryPagination,
    db_session: AsyncSession
):
    await callback.answer()

    categories = await get_all_chat_categories(
        session=db_session
    )

    await callback.message.edit_reply_markup(
        reply_markup=get_chat_categories_keyboard(
            categories=categories,
            page=callback_data.page
        )
    )


# ==================== ВЫБОР КАТЕГОРИИ ====================

@chats_router.callback_query(
    Search.waiting_for_select_category,
    ChatCategorySelect.filter()
)
@chats_router.callback_query(
    Search.waiting_for_select_category,
    F.data == "chats:find:category:all"
)
async def select_category(
    callback: CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession,
    callback_data: ChatCategorySelect | None = None,
):
    category_id = callback_data.id if callback_data else None

    if category_id is not None:
        category = await db_session.get(
            ChatCategory,
            category_id
        )

        if category is None:
            await callback.answer(
                "Категория не найдена",
                show_alert=True
            )
            return

    await callback.answer()

    await state.update_data(
        category=category_id
    )

    await state.set_state(
        Search.waiting_for_self_promo_allowed
    )

    await callback.message.edit_text(
        text=txt.FIND_CHAT_SELF_PROMO_ALLOWED,
        reply_markup=get_chat_self_promo_keyboard()
    )


# ==================== ВЫБОР САМОРЕКЛАМЫ ====================

@chats_router.callback_query(
    Search.waiting_for_self_promo_allowed,
    F.data.in_({
        f"chats:find:promo:{v}" for v in PROMO
    })
)
async def select_promo(
    callback: CallbackQuery,
    state: FSMContext
):
    await callback.answer()

    choice = callback.data.rsplit(":", 1)[1]

    await state.update_data(
        promo=choice
    )

    await state.set_state(
        Search.waiting_for_member_count
    )

    await callback.message.edit_text(
        text=txt.FIND_CHAT_MEMBER_COUNT,
        reply_markup=get_chat_member_count_keyboard()
    )


# ==================== КОЛИЧЕСТВО УЧАСТНИКОВ ====================

@chats_router.callback_query(
    Search.waiting_for_member_count,
    F.data.regexp(r"^chats:find:members:[0-9]{1,9}$")
)
async def select_members(
    callback: CallbackQuery,
    state: FSMContext
):
    await callback.answer()

    members = int(callback.data.rsplit(":", 1)[1])

    await state.update_data(
        members=members
    )

    await state.set_state(
        Search.waiting_for_activity
    )

    await callback.message.edit_text(
        text=txt.FIND_CHAT_ACTIVITY,
        reply_markup=get_chat_activity_keyboard()
    )


# ==================== ВЫБОР АКТИВНОСТИ ====================

@chats_router.callback_query(
    Search.waiting_for_activity,
    F.data.in_({
        f"chats:find:activity:{v}"
        for v in (*ACTIVITY, "any")
    }),
)
async def select_activity(
    callback: CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession
):
    data = await state.get_data()

    page = ChatPage(
        category=data["category"],
        promo=data["promo"],
        members=data["members"],
        activity=callback.data.rsplit(":", 1)[1],
    )

    await show_results(
        callback=callback,
        session=db_session,
        page=page,
        state=state
    )


# ==================== ПРОСМОТР ЧАТОВ ====================

@chats_router.callback_query(
    StateFilter(None),
    F.data == "chats:all"
)
@chats_router.callback_query(
    StateFilter(None),
    ChatPage.filter()
)
async def browse(
    callback: CallbackQuery,
    db_session: AsyncSession,
    callback_data: ChatPage | None = None
):
    await show_results(
        callback=callback,
        session=db_session,
        page=callback_data or ChatPage()
    )


# ==================== ОТОБРАЖЕНИЕ РЕЗУЛЬТАТОВ ====================

async def show_results(
    callback: CallbackQuery,
    session: AsyncSession,
    page: ChatPage,
    state: FSMContext | None = None,
):
    # Проверяем корректность критериев
    if page.promo not in PROMO or page.activity not in (*ACTIVITY, "any"):
        await callback.answer("Некорректные параметры поиска")
        return

    # Получаем чаты с учётом критериев
    chats = await find_chats(
        session=session,
        category_id=page.category,
        self_promo_allowed=PROMO[page.promo],
        min_members=page.members or None,
        activity=None if page.activity == "any" else page.activity,
    )

    # Завершаем сбор критериев
    if state is not None:
        await state.clear()

    # Если чаты не найдены
    if not chats:
        await callback.answer(
            "😕 Чатов с такими критериями не найдено."
            if state is not None
            else "😕 В каталоге пока нет чатов."
        )

        if callback.data != "chats:all":
            await callback.message.edit_text(
                text=txt.SELECT_CHATS_VIEW,
                reply_markup=get_chats_view_keyboard()
            )

        return

    await callback.answer()

    total = len(chats)

    # Определяем текущую страницу
    index = max(0, min(page.page, total - 1))

    chat = chats[index]

    members_count=f"{chat.members_count:,}".replace(",", " ")
    text = txt.CHAT_CARD.format(
        link=escape(chat.link),
        name=escape(chat.name),
        members_count=members_count,
        activity_emoji=ACTIVITY_EMOJIES[chat.activity_level.value],
        activity=ACTIVITY[chat.activity_level.value],
        language=escape(chat.language),
        promo="разрешена" if chat.self_promo_allowed else "запрещена"
    )

    await callback.message.edit_text(
        text=text,
        reply_markup=get_catalog_chats_keyboard(
            current_index=index,
            total_count=total,
            chat_link=chat.link,
            page=page,
        ),
        disable_web_page_preview=True
    )



@chats_router.callback_query(
    StateFilter(None),
    F.data == "chats:random"
)
@chats_router.callback_query(
    StateFilter(None),
    RandomChat.filter()
)
async def random_chat(
    callback: CallbackQuery,
    db_session: AsyncSession,
    callback_data: RandomChat | None = None,
):
    exclude_chat_id = callback_data.chat_id if callback_data else None

    chat = await get_random_chat(
        session=db_session,
        exclude_chat_id=exclude_chat_id
    )

    if chat is None:
        await callback.answer(
            txt.RANDOM_CHAT_NO_MORE
            if exclude_chat_id is not None
            else txt.RANDOM_CHAT_EMPTY,
            show_alert=True
        )
        return

    await callback.answer()

    members_count = f"{chat.members_count:,}".replace(",", " ")

    text = txt.CHAT_CARD.format(
        link=escape(chat.link),
        name=escape(chat.name),
        members_count=members_count,
        activity_emoji=ACTIVITY_EMOJIES[chat.activity_level.value],
        activity=ACTIVITY[chat.activity_level.value],
        language=escape(chat.language),
        promo="разрешена" if chat.self_promo_allowed else "запрещена"
    )

    await callback.message.edit_text(
        text=text,
        reply_markup=get_random_chat_keyboard(
            chat_id=chat.id,
            chat_link=chat.link
        ),
        disable_web_page_preview=True
    )



@chats_router.callback_query(
    StateFilter(None),
    F.data == "chats:current"
)
async def current_chat_page(callback: CallbackQuery):
    await callback.answer()