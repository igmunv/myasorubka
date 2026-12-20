import asyncio

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import CommandStart

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

TOKEN = os.environ["PUBLIC_BOT_TOKEN"]

ADMIN_ID = int(os.environ["ADMIN_USER_TG_ID"])

bot = Bot(token=TOKEN)
dp = Dispatcher()


dp.message.filter(
    F.from_user.id == ADMIN_ID,
    F.chat.type == "private",
)


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Отправь мне фотографии, и я верну их file_id.")


@dp.message(F.photo)
async def get_photo_id(message: Message):

    photo = message.photo[-1]

    print(photo.file_id)

    await message.answer(
        f"📷 <b>File ID:</b>\n\n"
        f"<code>{photo.file_id}</code>",
        parse_mode="HTML",
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())