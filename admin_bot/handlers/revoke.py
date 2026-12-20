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

from shared.keyboards import get_cancel_keyboard, get_yes_no_keyboard, get_main_admin_keyboard


revoke_router = Router()


ALLOWED_USER_IDS = [config.admin_user_tg_id]


class IsAllowedUser(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.from_user.id in ALLOWED_USER_IDS


revoke_router.message.filter(IsAllowedUser())
revoke_router.callback_query.filter(IsAllowedUser())


# не реализовано

