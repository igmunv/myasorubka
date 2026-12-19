"""Ручная проверка каталога. Один проход по снимку ID, черновик хранится в FSM."""
import logging
from html import escape
from secrets import token_hex

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import selectinload

from handlers.chats import LEVELS, PAGE, PROMO, normalize_link
from shared.config import config
from shared.db.models.chat import ActivityLevels, Chat
from shared.db.requests.chat import get_all_chat_categories
from shared.keyboards import get_cancel_keyboard, get_main_admin_keyboard


review_router = Router()
review_router.message.filter(F.from_user.id == config.admin_user_tg_id, F.chat.type == "private")
review_router.callback_query.filter(
    F.from_user.id == config.admin_user_tg_id, F.message.chat.type == "private"
)


class Review(StatesGroup):
    active = State()


STALE = "Карточка устарела. Используй последнее сообщение."
TEXT_FIELDS = {
    "name": "Введи новое название чата.",
    "link": "Пришли новую ссылку на чат или @username.",
    "members_count": "Сколько сейчас участников в чате?",
    "language": "На каком языке общаются в чате?",
}
FIELDS = {
    "name": "Название", "link": "Ссылка", "members_count": "Участники",
    "language": "Язык", "level": "Активность", "promo": "Самореклама",
    "categories": "Категории",
}


def snapshot(chat):
    return dict(name=chat.name, link=chat.link, members_count=chat.members_count,
                language=chat.language, level=chat.activity_level.value,
                promo="yes" if chat.self_promo_allowed else "no",
                categories=sorted(c.id for c in chat.categories),
                checked=chat.last_checked_at.isoformat() if chat.last_checked_at else None,
                created=chat.created_at.isoformat())


async def load(db, key, lock=False):
    query = select(Chat).options(selectinload(Chat.categories)).where(Chat.id == key)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return await db.scalar(query)


def card(d):
    v = d["draft"]
    names = [escape(d["names"].get(str(i), "Удалена")) for i in v["categories"]]
    return (
        f"🔎 <b>Проверка чатов · {d['index'] + 1} из {len(d['ids'])}</b>\n\n"
        f"💬 <b>{escape(v['name'])}</b>\n{escape(v['link'])}\n\n"
        f"👥 <b>Участников:</b> {format(v['members_count'], ',').replace(',', ' ')}\n"
        f"{LEVELS[v['level']]} активность\n"
        f"🌐 <b>Язык:</b> {escape(v['language'])}\n"
        f"📢 <b>Самореклама:</b> {PROMO[v['promo']]}\n"
        f"📁 <b>Категории:</b> {', '.join(names) or 'не указаны'}\n\n"
        f"📅 <i>Последняя проверка: {d['date']}</i>"
    )


def category_rows(d):
    items = list(d["names"].items())
    page, selected = d["page"], d["selection"]
    rows = [[(("✅ " if int(i) in selected else "") + label, "cat" + i)]
            for i, label in items[page * PAGE:(page + 1) * PAGE]]
    nav = []
    if page:
        nav.append(("◀️", "prev"))
    if (page + 1) * PAGE < len(items):
        nav.append(("▶️", "next"))
    if nav:
        rows.append(nav)
    rows.append([("❌ Снять все", "clear") if len(selected) == len(items)
                 else ("✅ Выбрать все", "all")])
    rows.append([(f"Готово ({len(selected)} из {len(items)})", "done")])
    return rows


async def show(message, state, d, screen, *, fresh=False):
    """Каждая клавиатура действительна только для одного экрана."""
    text = card(d)
    if screen == "check":
        text += "\n\n<b>Информация о чате всё ещё актуальна?</b>"
        rows = [[("✅ Да, всё верно", "ok")], [("❌ Нет, данные устарели", "wrong")],
                [("⏭ Пропустить", "skip"), ("🏁 Завершить", "stop")]]
    elif screen == "wrong":
        rows = [[("✏️ Изменить карточку", "edit")], [("🗑 Удалить из каталога", "delete")],
                [("↩️ Назад", "check")]]
    elif screen == "delete":
        text += "\n\n⚠️ <b>Удалить чат из каталога?</b> Это действие нельзя отменить."
        rows = [[("🗑 Да, удалить", "remove")], [("↩️ Не удалять", "wrong")]]
    elif screen == "edit":
        fields = [(label, key) for key, label in FIELDS.items()]
        rows = [fields[i:i+2] for i in range(0, len(fields), 2)]
        changed = [label for key, label in FIELDS.items() if d["draft"][key] != d["original"][key]]
        if changed:
            text += "\n\n✏️ <b>Изменения в черновике:</b> " + ", ".join(changed)
            rows.append([("✅ Сохранить и перейти дальше", "save")])
        else:
            text += "\n\n<b>Что хочешь изменить?</b>"
        rows.append([("↩️ Назад без сохранения", "discard")])
    elif screen == "categories":
        text = f"📁 <b>Категории чата</b> · Страница {d['page'] + 1}\n\nВыбери одну или несколько категорий."
        rows = category_rows(d)
        rows.append([("↩️ Назад без изменений", "edit")])
    else:
        if screen in TEXT_FIELDS:
            text += "\n\n✏️ <b>" + TEXT_FIELDS[screen] + "</b>"
            rows = []
        else:
            options = LEVELS if screen == "level" else PROMO
            rows = [[(label, "set" + value)] for value, label in options.items()]
        rows.append([("↩️ Назад", "edit")])
    token = token_hex(6)
    d.update(screen=screen, token=token, actions=[a for row in rows for _, a in row])
    buttons = [[InlineKeyboardButton(text=label, callback_data=f"checkchat:{token}:{action}")
                for label, action in row] for row in rows]
    link = d["draft"]["link"]
    if screen == "check" and normalize_link(link):
        buttons.insert(0, [InlineKeyboardButton(text="🔗 Открыть чат", url=normalize_link(link))])
    send = message.answer if fresh else message.edit_text
    await send(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
               disable_web_page_preview=True)
    await state.set_data(d)


async def finish(message, state, d):
    await state.clear()
    await message.answer(
        f"🏁 <b>Проверка завершена</b>\n\n✅ Подтверждено: {d['ok']}\n"
        f"✏️ Обновлено: {d['save']}\n🗑 Удалено: {d['remove']}\n"
        f"⏭ Пропущено: {d['skip']}\nОсталось: {len(d['ids']) - d['index']}",
        reply_markup=get_main_admin_keyboard(),
    )


async def advance(message, state, db, d, fresh=False):
    while d["index"] < len(d["ids"]):
        chat = await load(db, d["ids"][d["index"]])
        if chat:
            d.update(original=snapshot(chat), draft=snapshot(chat),
                     date=chat.last_checked_at.strftime("%d.%m.%y") if chat.last_checked_at else "ещё не проверяли",
                     names={str(c.id): c.name for c in await get_all_chat_categories(db)})
            return await show(message, state, d, "check", fresh=fresh)
        d["skip"] += 1
        d["index"] += 1
    if not fresh:
        await message.edit_text("Все чаты из списка обработаны.")
    await finish(message, state, d)


@review_router.message(StateFilter(None), F.text.in_({"🔎 Проверить чаты", "/checkchats"}))
async def begin(message: Message, state: FSMContext, db_session):
    ids = list(await db_session.scalars(select(Chat.id).order_by(
        Chat.last_checked_at.asc().nulls_first(), Chat.id)))
    if not ids:
        return await message.answer("💬 В каталоге пока нет чатов.", reply_markup=get_main_admin_keyboard())
    await message.answer("Начнём с чатов, которые дольше всего не проверяли. "
                         "«❌ Отмена» завершит проверку без сохранения текущего черновика.",
                         reply_markup=get_cancel_keyboard())
    await state.set_state(Review.active)
    await advance(message, state, db_session, dict(ids=ids, index=0, ok=0, save=0, remove=0, skip=0), True)


async def duplicate(db, link, key):
    links = await db.scalars(select(Chat.link).where(Chat.id != key))
    return any(normalize_link(other) == link for other in links)


@review_router.message(Review.active)
async def typed(message: Message, state: FSMContext, db_session):
    d = await state.get_data()
    value = (message.text or "").strip()
    if not d or value in ("❌ Отмена", "/cancel", "/start"):
        if d:
            return await finish(message, state, d)
        await state.clear()
        return await message.answer("Открой проверку заново.", reply_markup=get_main_admin_keyboard())
    field = d["screen"]
    if field not in TEXT_FIELDS:
        return await message.answer("Выбери действие под карточкой или нажми «❌ Отмена».")
    if field == "link":
        value = normalize_link(value)
        if not value:
            return await message.answer("Пришли ссылку на чат в Telegram или @username.")
        if await duplicate(db_session, value, d["ids"][d["index"]]):
            return await message.answer("Эта ссылка уже у другого чата. Пришли другую.")
    elif field == "members_count":
        value = "".join(value.split())
        if not value.isdecimal() or len(value) > 10 or not 1 <= int(value) <= 2147483647:
            return await message.answer("Введи целое число от 1 до 2 147 483 647.")
        value = int(value)
    else:
        limit = 128 if field == "name" else 64
        if not 1 <= len(value) <= limit or len(value.splitlines()) != 1:
            return await message.answer(f"Введи от 1 до {limit} символов в одну строку.")
    d["draft"][field] = value
    await show(message, state, d, "edit", fresh=True)


async def apply(db, d, action):
    key = d["ids"][d["index"]]
    chat = await load(db, key, lock=True)
    if not chat or snapshot(chat) != d["original"]:
        return "Карточка изменилась. Заверши проверку и открой её заново."
    if action == "remove":
        await db.delete(chat)
    else:
        if action == "save":
            draft = d["draft"]
            if draft["link"] != chat.link and await duplicate(db, draft["link"], key):
                return "Эта ссылка уже занята другим чатом."
            ids = set(draft["categories"])
            cats = [c for c in await get_all_chat_categories(db) if c.id in ids]
            if not ids or len(cats) != len(ids):
                return "Проверь категории. Список мог измениться."
            chat.categories = cats
            for field in TEXT_FIELDS:
                setattr(chat, field, draft[field])
            chat.activity_level = ActivityLevels(draft["level"])
            chat.self_promo_allowed = draft["promo"] == "yes"
        chat.last_checked_at = func.now()
    await db.commit()
    return None


@review_router.callback_query(F.data.startswith("checkchat:"))
async def choose(callback: CallbackQuery, state: FSMContext, db_session):
    q = callback
    d = await state.get_data()
    parts = q.data.split(":")
    if (await state.get_state() != Review.active.state or len(parts) != 3
            or parts[1] != d.get("token") or parts[2] not in d.get("actions", [])):
        return await q.answer(STALE)
    action = parts[2]
    screen = d["screen"]
    if action == "stop":
        await q.answer()
        await q.message.edit_text("Проверка остановлена.")
        return await finish(q.message, state, d)
    if action in ("ok", "remove", "save", "skip"):
        if action != "skip":
            try:
                error = await apply(db_session, d, action)
            except IntegrityError:
                await db_session.rollback()
                return await q.answer("Проверь ссылку и категории чата.", show_alert=True)
            except SQLAlchemyError:
                await db_session.rollback()
                logging.exception("Ошибка проверки чата")
                return await q.answer("Не удалось сохранить. Проверь каталог.", show_alert=True)
            if error:
                await db_session.rollback()
                return await q.answer(error, show_alert=True)
        d[action] += 1
        d["index"] += 1
        notice = {"ok": "Дата проверки обновлена", "skip": "Пропущено",
                  "save": "Изменения сохранены", "remove": "Чат удалён из каталога"}
        await q.answer(notice[action])
        return await advance(q.message, state, db_session, d)
    if action == "discard":
        d["draft"] = d["original"].copy()
        screen = "wrong"
    elif action == "categories":
        if not d["names"]:
            return await q.answer("Категорий пока нет.")
        d.update(selection=d["draft"]["categories"].copy(), page=0)
        screen = action
    elif action == "edit":
        screen = "edit"
    elif screen == "categories":
        selected = d["selection"]
        if action == "done":
            if not selected:
                return await q.answer("Выбери хотя бы одну категорию.")
            d["draft"]["categories"] = sorted(selected)
            screen = "edit"
        elif action in ("prev", "next"):
            d["page"] += 1 if action == "next" else -1
        elif action == "all":
            d["selection"] = list(map(int, d["names"]))
        elif action == "clear":
            d["selection"] = []
        else:
            key = int(action[3:])
            if key in selected:
                selected.remove(key)
            else:
                selected.append(key)
    elif action.startswith("set"):
        d["draft"][screen] = action[3:]
        screen = "edit"
    else:
        screen = action
    await q.answer()
    await show(q.message, state, d, screen)
