from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove, CallbackQuery
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter, TelegramAPIError

from sqlalchemy.ext.asyncio import AsyncSession

from states import BroadcastState

from shared.config import config

from shared.db.models.user import User, UserStatus
from shared.db.requests.user import get_all_user_ids

from aiogram.filters import Filter

from keyboards import get_cancel_keyboard, get_yes_no_keyboard, get_main_admin_keyboard

import html, asyncio, logging


broadcast_router = Router()
background_tasks: set[asyncio.Task] = set()


ALLOWED_USER_IDS = [config.superuser_tg_id]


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
        broadcast_handler(
            admin_id=callback.from_user.id,
            user_ids=user_ids,
            text=text,
            bot=public_bot,
            admin_bot=callback.bot
        )
    )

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


def start_background_task(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    background_tasks.add(task)
    task.add_done_callback(background_tasks.discard)
    return task


async def broadcast_handler(admin_id: int, user_ids: list[int], text: str, bot: Bot, admin_bot: Bot) -> None:

    sent = 0
    blocked = 0

    for user_id in user_ids:
        try:
            await bot.send_message(chat_id=user_id, text=text, parse_mode="HTML")
            sent += 1
            await asyncio.sleep(0.05)  # ~20 сообщений в секунду, чтобы не упереться в лимиты
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
            try:
                await bot.send_message(chat_id=user_id, text=text, parse_mode="HTML", disable_web_page_preview=True)
                sent += 1
            except TelegramAPIError:
                blocked += 1
        except TelegramForbiddenError:
            # Пользователь заблокировал бота или удалил чат
            blocked += 1
        except TelegramAPIError as e:
            logging.warning("Ошибка отправки пользователю %s: %s", user_id, e)

    await admin_bot.send_message(admin_id, f"🏁 Рассылка завершена!\n\nОтправлено: {sent}\nНедоступно/заблокировано: {blocked}")
    await bot.session.close()