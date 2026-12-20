import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder
from aiogram.client.session.aiohttp import AiohttpSession

from manager_bot.handlers.general import general_router
from manager_bot.middlewares.db import DbSessionMiddleware

from shared.config import config
from shared.utils.bot import create_bot
from shared.utils.redis import get_redis_url


async def main():

    logging.basicConfig(level=logging.INFO)
    
    storage = RedisStorage.from_url(
        get_redis_url(),
        key_builder=DefaultKeyBuilder(with_bot_id=True)
    )

    bot = create_bot(config.manager_bot_token, proxy_url=config.proxy_url)
    dp = Dispatcher(storage=storage)

    dp.update.middleware(DbSessionMiddleware())

    dp.include_router(general_router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
