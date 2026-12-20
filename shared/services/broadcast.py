from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter, TelegramAPIError
from aiogram.types.reply_markup_union import ReplyMarkupUnion
from aiogram.client.session.aiohttp import AiohttpSession

import asyncio, logging

from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.user import User
from shared.db.requests.user import get_user_by_id
from shared.keyboards import get_main_keyboard_by_user_role


async def run_broadcast(report_chat_id: int, 
                        user_ids: list[int], 
                        text: str, 
                        worker_bot: Bot, 
                        report_bot: Bot = None, 
                        reply_markup: ReplyMarkupUnion = None,
                        keyboard_by_role: bool = False, 
                        db_session: AsyncSession = None
                        ) -> None:

    sent = 0
    blocked = 0

    for user_id in user_ids:
        try:
            await send_message(worker_bot, user_id, text, reply_markup, keyboard_by_role, db_session)
            sent += 1
            await asyncio.sleep(0.05)  # ~20 сообщений в секунду, чтобы не упереться в лимиты
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
            try:
                await send_message(worker_bot, user_id, text, reply_markup, keyboard_by_role, db_session)
                sent += 1
            except TelegramAPIError:
                blocked += 1
        except TelegramForbiddenError:
            # Пользователь заблокировал бота или удалил чат
            blocked += 1
        except TelegramAPIError as err:
            logging.warning(
                "Ошибка отправки пользователю %s: %r (cause=%r)",
                user_id,
                err,
                err.__cause__,
                exc_info=True,
            )

    if report_bot:
        await report_bot.send_message(report_chat_id, f"🏁 Рассылка завершена!\n\nОтправлено: {sent}\nНедоступно/заблокировано: {blocked}")


async def send_message(worker_bot: Bot, 
                       user_id: int, text: str, 
                       reply_markup: ReplyMarkupUnion = None, keyboard_by_role: bool = False, 
                       db_session: AsyncSession = None):

    if keyboard_by_role and (not db_session or reply_markup):
        raise RuntimeError("db session is None or reply_markup != None")

    if keyboard_by_role:

        user = await get_user_by_id(db_session, user_id)
        reply_markup = get_main_keyboard_by_user_role(user)

    await worker_bot.send_message(chat_id=user_id, 
                                  text=text, 
                                  parse_mode="HTML", 
                                  disable_web_page_preview=True, 
                                  reply_markup=reply_markup)


def _collect_user_ids() -> list[int]:
    user_ids: list[int] = []
    print("Введите ID пользователей (пустая строка или Ctrl+D / Ctrl+Z — завершить):")

    while True:
        try:
            raw = input("> ").strip()
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print("\nВвод прерван.")
            break

        if not raw:
            break

        # Поддерживаем ввод нескольких ID через пробел или запятую
        tokens = raw.replace(",", " ").split()
        for token in tokens:
            try:
                uid = int(token)
                user_ids.append(uid)
            except ValueError:
                print(f"Пропущено некорректное значение: '{token}' (ожидается целое число)")

    return user_ids


async def main():

    import getpass
    
    report_chat_id = int(input("Report Chat ID: ").strip())
    user_ids = _collect_user_ids()
    if not user_ids:
        print("User list empty")
        return
    text = input("Text for users: ").strip()
    
    worker_bot_token = getpass.getpass("Worker Bot Token: ").strip()
    report_bot_token = getpass.getpass("Report Bot Token (optionally): ").strip()

    proxy_url = input("Proxy URL (optionally): ").strip()

    wb_session = AiohttpSession(proxy=proxy_url) if proxy_url else None
    worker_bot = Bot(token=worker_bot_token, session=wb_session)

    report_bot = None
    if report_bot_token:
        rb_session = AiohttpSession(proxy=proxy_url) if proxy_url else None
        report_bot = Bot(token=report_bot_token, session=rb_session)

    await run_broadcast(report_chat_id, user_ids, text, worker_bot, report_bot)

    worker_bot.session.close()
    if report_bot:
        report_bot.session.close()

    print("Done")


if __name__ == "__main__":
    asyncio.run(main())
