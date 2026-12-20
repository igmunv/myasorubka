from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram import Bot

from sqlalchemy.ext.asyncio import AsyncSession

from states import BroadcastState

from shared.config import config

from shared.db.requests.user import get_all_user_ids
from shared.db.models.user import User

from shared.services.broadcast import run_broadcast
from shared.services.tasks import start_background_task

from aiogram.filters import Filter

from shared.keyboards import get_cancel_keyboard, get_yes_no_keyboard, get_main_admin_keyboard, get_main_keyboard_by_user_role

import html


broadcast_router = Router()


ALLOWED_USER_IDS = [config.admin_user_tg_id]


class IsAllowedUser(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.from_user.id in ALLOWED_USER_IDS


broadcast_router.message.filter(IsAllowedUser())
broadcast_router.callback_query.filter(IsAllowedUser())


@broadcast_router.message(F.text == "📢 Рассылка")
async def handle_broadcast_button(message: Message, state: FSMContext, db_session: AsyncSession) -> None:

    await state.set_state(BroadcastState.waiting_for_text)

    await message.answer("📝 <b>Напиши текст для рассылки:</b>\n\nФото и видео пока не принимаются. Форматирование работает.", 
                         reply_markup=get_cancel_keyboard(), parse_mode="HTML")


@broadcast_router.message(BroadcastState.waiting_for_text, F.text != "❌ Отмена")
async def handle_broadcast_text_button(message: Message, state: FSMContext, db_session: AsyncSession) -> None:

    await state.set_state(BroadcastState.waiting_for_check)

    text = message.html_text

    await state.update_data(text=text)

    await message.answer("🔍 <b>Вот твой текст. Проверь его, всё верно?</b>", parse_mode="HTML", disable_web_page_preview=True)

    await message.answer(text, reply_markup=get_yes_no_keyboard(), parse_mode="HTML")


@broadcast_router.callback_query(BroadcastState.waiting_for_check, F.data == "confirm_yes")
async def process_yes_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    await state.set_state(BroadcastState.waiting_for_quest_send_main_keyboard)

    await callback.message.answer("🕹 <b>Отправлять главную клавиатуру?</b>", reply_markup=get_yes_no_keyboard())

    await callback.answer()


@broadcast_router.callback_query(BroadcastState.waiting_for_quest_send_main_keyboard, F.data == "confirm_yes")
async def process_yes_quest_send_main_keyboard_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await state.update_data(send_main_keyboard=True)
    await send_check_message_to_admin(callback, state, db_session)


@broadcast_router.callback_query(BroadcastState.waiting_for_quest_send_main_keyboard, F.data == "confirm_no")
async def process_no_quest_send_main_keyboard_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await state.update_data(send_main_keyboard=False)
    await send_check_message_to_admin(callback, state, db_session)


async def send_check_message_to_admin(
    callback: types.CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession,
) -> None:

    await state.set_state(BroadcastState.waiting_for_test_confirm)

    user_data = await state.get_data()
    text = user_data["text"]

    public_bot = get_public_bot()

    try:
        await public_bot.send_message(callback.from_user.id, text, parse_mode="HTML", disable_web_page_preview=True)

        await callback.message.answer("🔍 <b>Мясорубыч прислал тебе сообщение. Проверь его, всё верно?</b>", parse_mode="HTML", reply_markup=get_yes_no_keyboard())
    except Exception as e:
        await callback.message.answer(f"⚠️ <b>Ошибка отправки. Мясорубыч не смог отправить сообщение:</b>\n\n{html.escape(str(e))}", 
                                      parse_mode="HTML", reply_markup=get_main_admin_keyboard())
        await state.clear()

    await public_bot.session.close()
    await callback.answer()


@broadcast_router.callback_query(BroadcastState.waiting_for_check, F.data == "confirm_no")
async def process_no_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    await state.set_state(BroadcastState.waiting_for_text)
    
    await callback.message.answer("🔁 <b>Давай попробуем ещё раз. Напиши текст для рассылки:</b>\n\nФото и видео пока не принимаются. Форматирование работает.", 
                            reply_markup=get_cancel_keyboard(), parse_mode="HTML")

    await callback.answer()


@broadcast_router.callback_query(BroadcastState.waiting_for_test_confirm, F.data == "confirm_yes")
async def process_yes_test_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    user_data = await state.get_data()
    text = user_data.get("text")
    send_main_keyboard = user_data.get("send_main_keyboard")

    await state.clear()

    if not text:
        await callback.message.answer(
            "⚠️ Текст рассылки не найден. Начни заново.",
            reply_markup=get_main_admin_keyboard(),
        )
        await callback.answer()
        return

    public_bot = get_public_bot()

    user_ids = await get_all_user_ids(db_session)

    await callback.message.answer(
        f"📢 <b>Запускаю массовую рассылку на {len(user_ids)} пользователей!</b>",
        parse_mode="HTML",reply_markup=get_main_admin_keyboard()
    )

    start_background_task(
        run_broadcast(
            report_chat_id=callback.from_user.id,
            user_ids=user_ids,
            text=text,
            worker_bot=public_bot,
            report_bot=callback.bot,
            reply_markup=None, 
            keyboard_by_role=send_main_keyboard,
            db_session=db_session
        )
    )

    await public_bot.session.close()

    await callback.answer()


@broadcast_router.callback_query(BroadcastState.waiting_for_test_confirm, F.data == "confirm_no")
async def process_no_test_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    await state.set_state(BroadcastState.waiting_for_text)
    
    await callback.message.answer("🔁 <b>Давай попробуем ещё раз. Напиши текст для рассылки:</b>\n\nФото и видео пока не принимаются. Форматирование работает.", 
                            reply_markup=get_cancel_keyboard(), parse_mode="HTML")

    await callback.answer()

@broadcast_router.message(BroadcastState(), F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(f"Массовая отправка отменена", reply_markup=get_main_admin_keyboard())


def get_public_bot() -> Bot:
    proxy_url = config.proxy_url.get_secret_value() if config.proxy_url else None
    session = AiohttpSession(proxy=proxy_url) if proxy_url else None
    return Bot(token=config.public_bot_token.get_secret_value(), session=session)