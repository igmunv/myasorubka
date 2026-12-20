import json
from html import escape

from aiogram import Bot, Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from shared.config import config
from shared.keyboards import get_cancel_keyboard, get_main_admin_keyboard
from shared.db.conn import async_session_maker
from shared.db.models.ideas import Idea, IdeaPost, IdeaStatus, IdeaPostStatus
from shared.utils.redis import get_redis_client

ideas_router = Router()
ideas_router.callback_query.filter(F.from_user.id == config.admin_user_tg_id)
ideas_router.message.filter(F.from_user.id == config.admin_user_tg_id)
labels = {"idea": "Идея", "note": "Дополнение", "link": "Решение"}


class Rejection(StatesGroup):
    reason = State()


async def moderation_form(bot: Bot, data: dict) -> None:
    kind, key = data["kind"], data["id"]

    async with async_session_maker() as db:
        item = await db.get(Idea if kind == "idea" else IdeaPost, key)

        if not item or item.status != "wait":
            return

        idea = item if kind == "idea" else await db.get(Idea, item.idea)

        idea_text = (
            f"<blockquote>"
            f"<b>{escape(idea.title)}</b>\n\n"
            f"{escape(idea.body)}"
            f"</blockquote>"
        )

        if kind == "idea":
            body = (
                f"💡 <b>Новая идея №{idea.id}</b>\n\n"
                f"{idea_text}"
            )

        elif kind == "note":
            body = (
                f"💬 <b>Новое дополнение к идее №{idea.id}</b>\n\n"
                f"{idea_text}\n\n"
                f"✍️ <b>Текст дополнения:</b>\n\n"
                f"<blockquote>{escape(item.body)}</blockquote>"
            )

        elif kind == "link":
            body = (
                f"🔗 <b>Новое решение для идеи №{idea.id}</b>\n\n"
                f"{idea_text}\n\n"
                f"🚀 <b>Предложенное решение:</b>\n\n"
                f"<blockquote>{escape(item.body)}</blockquote>"
            )

        buttons = [
            InlineKeyboardButton(
                text=name,
                callback_data=f"review:{kind}:{key}:{action}"
            )
            for name, action in [
                ("✅ Принять", "open"),
                ("❌ Отклонить", "fail")
            ]
        ]

        await bot.send_message(
            config.admin_user_tg_id,
            body,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[buttons]),
            disable_web_page_preview=True
        )


async def decide(db, kind, key, status, reason=""):
    model = Idea if kind == "idea" else IdeaPost
    item = await db.scalar(select(model).where(model.id == key, model.status == "wait").with_for_update())
    if not item:
        return "Заявка уже обработана."
    idea = item if kind == "idea" else await db.get(Idea, item.idea, with_for_update=True)
    if kind != "idea" and idea.status != "open":
        status, reason = "fail", "Идея закрыта."
    item.status = IdeaStatus(status) if kind == "idea" else IdeaPostStatus(status)
    await db.commit()
    queue = get_redis_client()
    data = {
        "_type": "exchange",
        "event": status,
        "idea_id": idea.id,
        "user_id": item.author,
        "title": idea.title,
        "kind": kind,
        "reason": reason,
    }

    # Передаём текст дополнения для уведомления автора.
    if kind in ("note", "link"):
        data["body"] = item.body
        data["post_id"] = item.id
    await queue.lpush("admin_public_moder_queue", json.dumps(data))
    if kind != "idea" and status == "open" and item.author != idea.author:
        data.update(user_id=idea.author, event="updated")
        await queue.lpush("admin_public_moder_queue", json.dumps(data))
    return "✅ Одобрено" if status == "open" else "❌ Отклонено"


@ideas_router.callback_query(StateFilter(None), F.data.startswith("review:"))
async def review(callback, state, db_session):
    _, kind, key, status = callback.data.split(":")
    if status == "fail":
        await state.set_state(Rejection.reason)
        await state.update_data(kind=kind, key=int(key), mid=callback.message.message_id)
        await callback.message.answer("Напиши причину отклонения.", reply_markup=get_cancel_keyboard())
        return await callback.answer()
    result = await decide(db_session, kind, int(key), status)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer(result)


@ideas_router.message(Rejection.reason, F.text)
async def reject(message, state, db_session):
    if message.text in ("❌ Отмена", "/cancel"):
        await state.clear()
        return await message.answer("Отменено.", reply_markup=get_main_admin_keyboard())
    reason = message.text.strip()
    if not 1 <= len(reason) <= 500:
        return await message.answer("Введи от 1 до 500 символов.", reply_markup=get_cancel_keyboard())
    data = await state.get_data()
    result = await decide(db_session, data["kind"], data["key"], "fail", reason)
    await state.clear()
    await message.answer(result, reply_markup=get_main_admin_keyboard())
    await message.bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=data["mid"], reply_markup=None)


@ideas_router.message(StateFilter(None), F.text == "/ideas_pending")
async def pending(message, db_session):
    """Repeat up to ten pending cards after an interrupted Redis delivery."""
    items = []
    for model in (Idea, IdeaPost):
        query = select(model).where(model.status == "wait").order_by(model.id).limit(10 - len(items))
        items.extend((await db_session.scalars(query)).all())
    if not items:
        return await message.answer("Нет заявок на проверку.")
    for item in items:
        await moderation_form(message.bot, dict(kind=getattr(item, "kind", "idea"), id=item.id))
