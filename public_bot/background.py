import asyncio
import json
import html

import redis.asyncio as aioredis

from aiogram import Bot

from shared.keyboards import get_retry_registration_keyboard, get_fix_project_button, get_my_projects_button
from shared.config import config


async def start_notification_worker(bot: Bot):
    
    redis_client = aioredis.from_url(f"redis://default:{config.redis_password.get_secret_value()}@redis:6379/0")

    while True:
        try:
            result = await redis_client.brpop("admin_public_moder_queue", timeout=0)
            if result:
                _, raw_data = result
                data = json.loads(raw_data.decode("utf-8"))

                _type = data["_type"]

                if _type == "registration":
                
                    user_id = data["user_id"]
                    decision = data["decision"]
                    reason = data["reason"]

                    # Шлем сообщение пользователю
                    if decision == "approved":
                        await bot.send_message(
                            user_id,
                            "🎉 <b>Твой профиль одобрен!</b>\n\n"
                            "Теперь ты можешь отправлять свои проекты на Мясорубку! 🚀\n\n"
                            "Переходи к отправке проекта и заявляй о себе нашему комьюнити 🥩",
                            parse_mode="HTML"
                        )
                    else:
                        await bot.send_message(
                            user_id,
                            "❌ <b>Профиль пока не прошёл модерацию</b>\n\n"
                            "Причина:\n"
                            f"<blockquote>{html.escape(str(reason))}</blockquote>\n\n"
                            "Исправь указанные недочёты и отправь профиль на проверку ещё раз 👇",
                            parse_mode="HTML",
                            reply_markup=get_retry_registration_keyboard()
                        )

                if _type == "project_submit":

                    user_id = data["user_id"]
                    decision = data["decision"]
                    reason = data["reason"]
                    project_name = data["project_name"]
                    project_link = data["project_link"]
                    project_id = data["project_id"]
                    

                    project_info = f'<a href="{html.escape(project_link)}">{html.escape(project_name)}</a>'

                    if decision == "approved":
                        await bot.send_message(
                            user_id,
                            f"🎉 <b>Проект {project_info} одобрен!</b>\n\n"
                            "Он добавлен в общую базу Мясорубки и теперь ждёт "
                            "автоматического отбора в один из будущих батлов.\n\n"
                            "📩 Если проект попадёт в батл, бот сообщит тебе об этом.\n"
                            "А пока можешь заглянуть в «Мои проекты» и посмотреть его статус!",
                            parse_mode="HTML",
                            reply_markup=get_my_projects_button(),
                            disable_web_page_preview=True
                        )
                        
                    else:
                        await bot.send_message(
                            user_id,
                            f"❌ <b>Проект {project_info} не прошёл модерацию</b>\n\n"
                            f"<b>Причина:</b>\n"
                            f"<blockquote>{html.escape(reason)}</blockquote>\n\n"
                            "✏️ Исправь проект с учётом замечаний и отправь его на повторную модерацию.\n\n"
                            "Новый проект создавать не нужно — этот слот останется за тобой.",
                            parse_mode="HTML",
                            reply_markup=get_fix_project_button(project_id=project_id),
                            disable_web_page_preview=True
                        )
                    
        except Exception as e:
            print(f"Ошибка в воркере уведомлений: {e}")
            await asyncio.sleep(3)
