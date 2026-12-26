import asyncio
import logging
from datetime import timedelta

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder
from aiogram.client.session.aiohttp import AiohttpSession

from shared.db.conn import async_session_maker
from database.init_categories import sync_categories as sync_db_cats
from database.init_chat_categories import sync_chat_categories as sync_db_chat_cats

from handlers.general import general_router
from handlers.developer.registration import registration_router
from handlers.developer.project_submit import project_submit_router
from handlers.developer.profile import profile_router
from handlers.fallback import fallback_router
from handlers.welcome import welcome_router
from handlers.settings import settings_router
from handlers.ideas import ideas_router
from handlers.catalog import catalog_router
from handlers.chats import chats_router
from handlers.projects import projects_router
from handlers.developer.mentorship import mentorship_router

from middlewares.db import DbSessionMiddleware
from middlewares.welcome import WelcomeUserMiddleware
from middlewares.chat_search import ChatSearchMiddleware
from middlewares.analytics import AnalyticsMiddleware

from shared.config import config
from shared.utils.bot import create_bot
from shared.utils.redis import get_redis_url

from background import start_notification_worker


async def main():

    logging.basicConfig(level=logging.INFO)

    async with async_session_maker() as session:
        await sync_db_cats(session)
        await sync_db_chat_cats(session)
    
    storage = RedisStorage.from_url(
        get_redis_url(),
        key_builder=DefaultKeyBuilder(with_bot_id=True),
        state_ttl=timedelta(days=1),
        data_ttl=timedelta(days=1)
    )

    bot = create_bot(config.public_bot_token, proxy_url=config.proxy_url)

    dp = Dispatcher(storage=storage, events_isolation=storage.create_isolation())

    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(WelcomeUserMiddleware())

    dp.message.outer_middleware(ChatSearchMiddleware())

    # Статистика нажатий на разделы
    analytics = AnalyticsMiddleware()

    # Главное меню
    profile_router.message.middleware(analytics)
    settings_router.message.middleware(analytics)
    catalog_router.message.middleware(analytics)

    # Настройки из профиля
    settings_router.callback_query.middleware(analytics)

    # Разделы каталога
    catalog_router.callback_query.middleware(analytics)
    projects_router.callback_query.middleware(analytics)
    ideas_router.callback_query.middleware(analytics)
    mentorship_router.callback_query.middleware(analytics)
    chats_router.callback_query.middleware(analytics)

    dp.include_router(welcome_router)
    
    dp.include_router(chats_router)
    dp.include_router(projects_router)
    dp.include_router(mentorship_router)
    dp.include_router(ideas_router)

    dp.include_router(settings_router)
    dp.include_router(catalog_router)
    dp.include_router(profile_router)
    
    dp.include_router(registration_router)
    dp.include_router(project_submit_router)

    dp.include_router(general_router)
    dp.include_router(fallback_router)
    
    asyncio.create_task(start_notification_worker(bot))

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
