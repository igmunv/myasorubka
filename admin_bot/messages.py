from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import html


async def send_user_reg_approval_form(bot: Bot, chat_id: int, user_id: int, 
                                      name: str, portfolio: str, about: str, revision: str
                                      ):

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Принять", callback_data=f"reviewu:approve:{user_id}:{revision}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reviewu:reject:{user_id}:{revision}")
        ]
    ])

    # Отправляем карточку в чат модераторов
    await bot.send_message(
        chat_id=chat_id,
        text=(
            f"🚨 <b>Новый участник на мясорубку!</b>\n\n"
            f"👤 Имя: <b>{html.escape(name)}</b>\n"
            f"🔗 Портфолио: {html.escape(portfolio)}\n"
            f"📝 О себе: {html.escape(about)}\n"
        ),
        parse_mode="HTML",
        reply_markup=kb, 
        disable_web_page_preview=True
    )


async def send_project_approval_form(bot: Bot, chat_id: int, user_id: int, 
                                     project_id: int, link: str, name: str, 
                                     subtitle: str, summ: str, uniq: str, 
                                     cat: str, scat: str, idea, revision: str, previous: str = ""
                                     ):

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Принять", callback_data=f"reviewp:approve:{project_id}:{revision}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reviewp:reject:{project_id}:{revision}")
        ]
    ])

    await bot.send_message(
        chat_id=chat_id,
        text=(
            (previous or "🆕 <b>Проект на проверку</b>\n\n") +
            f'🔢 <b><a href="{html.escape(link)}">{html.escape(name)} — {html.escape(subtitle)}</a></b>\n'
            f"<b>👉 Суть: </b>{html.escape(summ)}\n"
            f"<b>🔥 Почему круто: </b>{html.escape(uniq)}\n\n"
            f"📁 <b>Категория: </b>{html.escape(cat)}\n"
            f"🏷️ <b>Подкатегория: </b>{html.escape(scat)}\n"
            + (f"\n💡 <b>Проверь соответствие идее №{idea.id}</b>\n"
               f"{html.escape(idea.title)}\n{html.escape(idea.body[:950] if previous else idea.body)}" if idea else "")
        ),
        parse_mode="HTML",
        reply_markup=kb, 
        disable_web_page_preview=True
    )