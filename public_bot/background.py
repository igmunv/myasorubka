import texts.notifications as txt

import asyncio
import json
import html

from aiogram import Bot

from shared.keyboards import get_retry_registration_keyboard, get_fix_project_button, get_my_projects_button
from shared.utils.redis import get_redis_client


async def start_notification_worker(bot: Bot):
    
    redis_client = get_redis_client()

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
                            txt.PROFILE_APPROVED,
                            parse_mode="HTML"
                        )
                    else:
                        await bot.send_message(
                            user_id,
                            txt.PROFILE_REJECTED.format(reason=html.escape(str(reason))),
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
                    

                    project_info = txt.PROJECT_LINK.format(project_link=html.escape(project_link), project_name=html.escape(project_name))

                    if decision == "approved":
                        await bot.send_message(
                            user_id,
                            txt.PROJECT_APPROVED.format(project_info=project_info),
                            parse_mode="HTML",
                            reply_markup=get_my_projects_button(),
                            disable_web_page_preview=True
                        )
                        
                    else:
                        await bot.send_message(
                            user_id,
                            txt.PROJECT_REJECTED.format(project_info=project_info, reason=html.escape(reason)),
                            parse_mode="HTML",
                            reply_markup=get_fix_project_button(project_id=project_id),
                            disable_web_page_preview=True
                        )
                    
        except Exception as e:
            print(f"Ошибка в воркере уведомлений: {e}")
            await asyncio.sleep(3)
