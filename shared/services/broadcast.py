from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter, TelegramAPIError

import asyncio, logging


async def run_broadcast(report_chat_id: int, user_ids: list[int], text: str, worker_bot: Bot, report_bot: Bot = None) -> None:

    sent = 0
    blocked = 0

    for user_id in user_ids:
        try:
            await worker_bot.send_message(chat_id=user_id, text=text, parse_mode="HTML")
            sent += 1
            await asyncio.sleep(0.05)  # ~20 сообщений в секунду, чтобы не упереться в лимиты
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
            try:
                await worker_bot.send_message(chat_id=user_id, text=text, parse_mode="HTML", disable_web_page_preview=True)
                sent += 1
            except TelegramAPIError:
                blocked += 1
        except TelegramForbiddenError:
            # Пользователь заблокировал бота или удалил чат
            blocked += 1
        except TelegramAPIError as e:
            logging.warning("Ошибка отправки пользователю %s: %s", user_id, e)

    if report_bot:
        await report_bot.send_message(report_chat_id, f"🏁 Рассылка завершена!\n\nОтправлено: {sent}\nНедоступно/заблокировано: {blocked}")