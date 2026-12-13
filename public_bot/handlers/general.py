from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import get_main_keyboard_by_user_role, get_halloffame_keyboard, get_catalog_keyboard
from shared.keyboards import HallOfFamePaginationCallback

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.battle import BattleWinner

from shared.db.requests.battle import get_battle_winners

import html


general_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role != UserRole.NEW


general_router.message.filter(IsAllowedUser())


@general_router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_session: AsyncSession, user: User):

    await state.clear()
        
    if user.status == UserStatus.NEW:
        await message.answer(f"С возвращением!", reply_markup=get_main_keyboard_by_user_role())

    else:
        await message.answer(f"С возвращением, {user.name}!", reply_markup=get_main_keyboard_by_user_role())


@general_router.message(StateFilter(None), F.text == "🗂️ Каталог")
async def cmd_catalog(message: Message, state: FSMContext, db_session: AsyncSession):

    await message.answer(
        text="🗂️ <b>Каталог Мясорубки</b>\n\n"
            "Здесь собраны полезные ресурсы для разработчиков и пользователей:\n"
            "• <b>Зал славы</b> — проекты-победители прошлых батлов.\n"
            "• <b>Проекты</b> — полный список проектов, которые когда-либо кидали в Мясорубку.\n"
            "• <b>Чаты</b> — сообщества для продвижения проектов и нетворкинга.",
        reply_markup=get_catalog_keyboard(),
        disable_web_page_preview=True
    )


@general_router.message(StateFilter(None), F.text == "🏆 Зал славы")
async def cmd_hof(message: Message, state: FSMContext, db_session: AsyncSession):
    winners = await get_battle_winners(db_session)
        
    if not winners:
        await message.answer("🦗 <b>Зал славы пуст...</b>", show_alert=True, parse_mode="HTML")
        return
        
    current_index = 0
    current_project = winners[current_index]
    
    # 4. Формируем текст и клавиатуру с помощью наших функций из прошлого шага
    text = await format_hof_project_text(current_project, db_session, len(winners), current_index=current_index)
    keyboard = get_halloffame_keyboard(current_index, len(winners))
    
    # 5. Отправляем сообщение пользователю
    await message.answer(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )


async def format_hof_project_text(hof: BattleWinner, db_session, total_count, current_index) -> str:

    TEXT = (
        f'🏛 <b>Зал славы: </b>{current_index + 1} из {total_count}\n\n'
        f'<b><a href="{html.escape(hof.project.link)}">{html.escape(hof.project.name)}</a></b> — {html.escape(hof.project.subtitle)}\n\n'
        f'🥇 <b>Автор:</b> {html.escape(hof.project.user.name)}\n'
        f'💬 <b>О себе:</b> {html.escape(hof.project.user.about)}\n'
        f'<b><a href="{html.escape(hof.project.user.portfolio)}">🔗 Найти автора можно здесь</a></b>\n'
    )

    return TEXT


@general_router.callback_query(HallOfFamePaginationCallback.filter())
async def process_pagination(callback: types.CallbackQuery, callback_data: HallOfFamePaginationCallback, db_session: AsyncSession):
    user_id = callback.from_user.id
    target_index = callback_data.index
    
    projects = await get_battle_winners(db_session)
    
    if not projects:
        await callback.answer("🦗 <b>Зал славы пуст...</b>", show_alert=True)
        return

    if target_index >= len(projects):
        target_index = 0
        
    current_project = projects[target_index]
    
    # 2. Формируем новый текст и клавиатуру
    text = await format_hof_project_text(current_project, db_session, len(projects), current_index=target_index)
    keyboard = get_halloffame_keyboard(target_index, len(projects))
    
    # 3. Обновляем сообщение (вместо отправки нового!)
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )
    await callback.answer() # Убираем часики с кнопки