import logging

from aiogram import BaseMiddleware
from typing import Callable, Dict, Any, Awaitable
from aiogram.types import TelegramObject, Message, User as TelegramUser
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError

from shared.db.models.user import User, UserStatus
from shared.db.requests.user_activity import register_user_activity
from shared.keyboards import get_go_keyboard

import texts.welcome as txt


class WelcomeUserMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:

        event_user: TelegramUser | None = data.get("event_from_user")
        db_session: AsyncSession | None = data.get("db_session")
        bot = data.get("bot")

        if event_user and db_session:
            user = await db_session.get(User, event_user.id)

            is_new_user = user is None

            # Пользователь уже существует
            if user:
                if event_user.username and not user.username:
                    user.username = event_user.username
                    await db_session.commit()

            # Создаём нового пользователя
            else:
                user = User(
                    id=event_user.id,
                    username=event_user.username,
                    name=None,
                    portfolio=None,
                    about=None,
                    status=UserStatus.NEW
                )

                db_session.add(user)

                try:
                    await db_session.commit()
                except Exception:
                    await db_session.rollback()
                    raise

            data["user"] = user

            message = getattr(event, "message", None)
            callback = getattr(event, "callback_query", None)

            # Регистрируем ежедневную активность пользователя
            if not event_user.is_bot and (message or callback):
                try:
                    await register_user_activity(
                        session=db_session,
                        user_id=event_user.id
                    )
                except SQLAlchemyError:
                    await db_session.rollback()
                    logging.exception(
                        "Ошибка записи активности пользователя %s",
                        event_user.id
                    )
                    await db_session.refresh(user)

            # Отправляем приветствие новому пользователю
            if is_new_user and isinstance(message, Message) and bot:
                await bot.send_message(
                    chat_id=message.chat.id,
                    text=txt.WELCOME_TEXT,
                    reply_markup=get_go_keyboard()
                )

                return

        return await handler(event, data)