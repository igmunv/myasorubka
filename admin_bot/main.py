from handlers.ideas import ideas_router
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder
from aiogram.client.session.aiohttp import AiohttpSession

from handlers.broadcast import broadcast_router
from handlers.moderation import moderation_router
from handlers.chats import chats_router
from handlers.chat_review import review_router
from handlers.getters import getters_router
from handlers.general import general_router

from middlewares.db import DBSessionMiddleware

from shared.config import config
from shared.utils.bot import create_bot
from shared.utils.redis import get_redis_url

from background import start_moderation_worker

async def main():

    logging.basicConfig(level=logging.INFO)
    
    storage = RedisStorage.from_url(
        get_redis_url(),
        key_builder=DefaultKeyBuilder(with_bot_id=True)
    )

    bot = create_bot(config.admin_bot_token, proxy_url=config.proxy_url)

    dp = Dispatcher(storage=storage, events_isolation=storage.create_isolation())

    dp.update.middleware(DBSessionMiddleware())

    dp.include_router(ideas_router)
    dp.include_router(moderation_router)
    dp.include_router(getters_router)
    dp.include_router(chats_router)
    dp.include_router(review_router)
    dp.include_router(general_router)
    dp.include_router(broadcast_router)

    asyncio.create_task(start_moderation_worker(bot))

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
