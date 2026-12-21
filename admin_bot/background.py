from shared.db.conn import async_session_maker
from handlers.getters import deliver
from handlers.ideas import moderation_form
import asyncio
import json
import redis.exceptions as rexc

from shared.utils.redis import get_redis_client

from aiogram import Bot


async def start_moderation_worker(bot: Bot) -> None:
    """Получаем ID из очереди, а содержимое карточки читаем из базы."""
    redis_client = get_redis_client()
    print("🟢 Воркер модерации второго бота запущен...")

    while True:
        try:
            result = await redis_client.brpop("public_admin_moder_queue", timeout=10)
            if result:
                _, raw_data = result
                data = json.loads(raw_data.decode("utf-8"))

                _type = data["_type"]

                if _type == "exchange":
                    await moderation_form(bot, data)
                    continue

                if _type in ("registration", "project_submit"):
                    kind = "profile" if _type == "registration" else "project"
                    key = data["user_id"] if kind == "profile" else data["project_id"]
                    async with async_session_maker() as session:
                        await deliver(bot, session, kind, key)


        except rexc.TimeoutError:
            pass    

        except Exception as e:
            print(f"Ошибка в воркере модерации: {e}")
            await asyncio.sleep(3)