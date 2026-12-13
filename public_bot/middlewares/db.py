from aiogram import BaseMiddleware
from typing import Callable, Dict, Any, Awaitable
from aiogram.types import TelegramObject
from shared.db.conn import async_session_maker
from aiogram.types import TelegramObject, Message, User as TelegramUser
from sqlalchemy.ext.asyncio import AsyncSession
from shared.db.models.user import User, UserStatus
from shared.keyboards import get_main_keyboard


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        async with async_session_maker() as session:
            data["db_session"] = session
            return await handler(event, data)


class RegisterUserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        event_user: TelegramUser | None = data.get("event_from_user")
        db_session: AsyncSession | None = data.get("db_session")
        bot = data.get("bot")  # Получаем экземпляр бота из контекста aiogram

        if event_user and db_session:
            user = await db_session.get(User, event_user.id)
            if user:

                if event_user.username and not user.username:
                    user.username = event_user.username
                    await db_session.commit()

            else:
                # 1. Создаем нового пользователя в БД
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

                message = getattr(event, "message", None)

                if isinstance(message, Message) and bot:

                    await bot.send_message(
                        chat_id=message.chat.id,
                        text=(
                            "🥩 <b>Добро пожаловать на Мясорубку!</b>\n\n"
                            "Здесь разработчики представляют свои проекты, "
                            "соревнуются в еженедельных батлах, а комьюнити выбирает победителей.\n\n"
                            "👇 <b>Что можно делать в боте?</b>\n\n"
                            "🏆 <b>Зал славы</b> — смотреть победителей прошлых батлов. "
                            "Доступно без регистрации.\n"
                            "🚀 <b>Отправить проект</b> — представить свой проект "
                            "и получить шанс попасть в батл. После регистрации.\n\n"
                            "⚒️ <b>Как попасть в батл?</b>\n\n"
                            "1️⃣ Регистрируешься: указываешь имя, ссылку на себя "
                            "и немного рассказываешь о себе.\n"
                            "2️⃣ Профиль проходит модерацию.\n"
                            "3️⃣ После одобрения можешь отправить свой проект.\n"
                            "4️⃣ Проект тоже проходит модерацию и после одобрения "
                            "попадает в общую базу, где ждёт отбора в батл.\n\n"
                            "🥊 Каждое воскресенье три проекта участвуют в батле, "
                            "а комьюнити выбирает победителя. В субботу подводим итоги!\n\n"
                            "Ну что, заглянем в Зал славы или подготовим твой профиль для участия в батлах? 👇"
                        ),
                        parse_mode="HTML",
                        reply_markup=get_main_keyboard()
                    )

                    return

            data["user"] = user

        return await handler(event, data)