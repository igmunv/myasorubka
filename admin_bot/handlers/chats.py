"""Добавление чатов в каталог из личных сообщений администратора."""
import logging
import re
from html import escape
from urllib.parse import urlsplit

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from shared.config import config
from shared.db.models.chat import ActivityLevels, Chat
from shared.db.requests.chat import create_chat, get_all_chat_categories
from shared.keyboards import get_cancel_keyboard, get_main_admin_keyboard


chats_router = Router()
chats_router.message.filter(F.from_user.id == config.admin_user_tg_id, F.chat.type == "private")
chats_router.callback_query.filter(
    F.from_user.id == config.admin_user_tg_id, F.message.chat.type == "private"
)


class AddChat(StatesGroup):
    name = State()
    link = State()
    members = State()
    language = State()
    activity = State()
    promo = State()
    categories = State()
    preview = State()


PAGE = 7
LEVELS = {"high": "🔥 Высокая", "medium": "⚡ Средняя", "low": "💤 Низкая"}
PROMO = {"yes": "✅ Разрешена", "no": "❌ Запрещена"}
STALE = "Эта кнопка устарела. Используй последнюю карточку."
DUPLICATE = "Такой чат уже есть в каталоге. Пришли другую ссылку или нажми «❌ Отмена»."


def normalize_link(raw: str) -> str | None:
    raw = raw.strip()
    if raw.startswith("@"):
        raw = "t.me/" + raw[1:]
    if not raw or len(raw) > 256 or any(c.isspace() for c in raw):
        return None
    try:
        url = urlsplit(raw if "://" in raw else "https://" + raw)
    except ValueError:
        return None
    if url.scheme not in ("http", "https") or url.netloc.lower() not in {
        "t.me", "telegram.me", "www.t.me", "www.telegram.me"
    }:
        return None
    path = url.path.removeprefix("/").removesuffix("/")
    invite = re.fullmatch(r"(?:\+|joinchat/)([a-zA-Z0-9_-]+)", path)
    if invite:
        return "https://t.me/+" + invite[1]
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{2,31}", path):
        return None
    if path.lower() in {"joinchat", "share", "proxy", "socks", "addstickers", "login", "addemoji"}:
        return None
    return "https://t.me/" + path.lower()


async def exists(db: AsyncSession, link: str) -> bool:
    # Старые записи могли быть добавлены вручную в другом формате.
    return any(normalize_link(current) == link for current in await db.scalars(select(Chat.link)))


def button(text, action):
    return InlineKeyboardButton(text=text, callback_data="addchat:" + action)


def keyboard(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def prompt(message, state, step, text, rows):
    sent = await message.answer(text, reply_markup=keyboard(rows), disable_web_page_preview=True)
    await state.update_data(prompt_id=sent.message_id)
    await state.set_state(step)


async def start(message, state):
    await state.set_data({"selected": []})
    await state.set_state(AddChat.name)
    await message.answer(
        "💬 <b>Добавление IT-чата</b>\n\n1️⃣ Как называется чат?\n\n"
        "В любой момент можно нажать «❌ Отмена».",
        reply_markup=get_cancel_keyboard(),
    )


@chats_router.message(StateFilter(None), F.text.in_({"💬 Добавить чат", "/addchat"}))
async def begin(message: Message, state: FSMContext, db_session: AsyncSession):
    if not await get_all_chat_categories(db_session):
        return await message.answer("Нет категорий чатов. Запусти public_bot для их загрузки.")
    await start(message, state)


@chats_router.message(StateFilter(AddChat), F.text.in_({"❌ Отмена", "/cancel", "/start"}))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Добавление чата отменено.", reply_markup=get_main_admin_keyboard())


@chats_router.message(StateFilter(AddChat))
async def input_field(message: Message, state: FSMContext, db_session: AsyncSession):
    step = await state.get_state()
    value = (message.text or "").strip()
    if step == AddChat.name.state:
        if not 1 <= len(value) <= 128 or len(value.splitlines()) != 1:
            return await message.answer("Введи название в одну строку, от 1 до 128 символов.")
        await state.update_data(name=value)
        await state.set_state(AddChat.link)
        return await message.answer("2️⃣ <b>Пришли ссылку на чат</b>\n\nНапример, https://t.me/example или @example.")
    if step == AddChat.link.state:
        link = normalize_link(value)
        if not link:
            return await message.answer("Пришли @username, ссылку на чат или приглашение t.me/+…")
        if await exists(db_session, link):
            return await message.answer(DUPLICATE)
        await state.update_data(link=link)
        await state.set_state(AddChat.members)
        return await message.answer("3️⃣ <b>Сколько участников в чате?</b>\n\nВведи число, например 1500.")
    if step == AddChat.members.state:
        value = "".join(value.split())
        if not re.fullmatch(r"[0-9]{1,10}", value) or not 1 <= int(value) <= 2147483647:
            return await message.answer("Введи целое число от 1 до 2 147 483 647.")
        await state.update_data(members_count=int(value))
        return await prompt(message, state, AddChat.language,
                            "4️⃣ <b>На каком языке общаются в чате?</b>\n\nВыбери русский или напиши свой вариант.",
                            [[button("🇷🇺 Русский", "ru")]])
    if step == AddChat.language.state:
        if not 1 <= len(value) <= 64 or len(value.splitlines()) != 1:
            return await message.answer("Укажи язык в одну строку, от 1 до 64 символов.")
        return await activity(message, state, value)
    await message.answer("Выбери действие под последним сообщением или нажми «❌ Отмена».")


async def activity(message, state, language):
    await state.update_data(language=language)
    await prompt(message, state, AddChat.activity, "5️⃣ <b>Какая активность в чате?</b>",
                 [[button(label, key)] for key, label in LEVELS.items()])


async def categories(q, state, items, selected, page):
    last = (len(items) - 1) // PAGE
    page = max(0, min(page, last))
    rows = [[button(("✅ " if cat.id in selected else "") + cat.name, f"cat:{cat.id}")]
            for cat in items[page * PAGE:(page + 1) * PAGE]]
    nav = []
    if page:
        nav.append(button("◀️", "prev"))
    if page < last:
        nav.append(button("▶️", "next"))
    if nav:
        rows.append(nav)
    if len(selected) == len(items):
        rows.append([button("❌ Снять все", "clear")])
    else:
        rows.append([button("✅ Выбрать все", "all")])
    rows.append([button(f"Готово ({len(selected)} из {len(items)})", "done")])
    await q.message.edit_text(
        f"7️⃣ <b>Выбери категории чата</b> · {page + 1}/{last + 1}\n\n"
        "«Выбрать все» отмечает категории на всех страницах. Нажми на категорию, чтобы снять или поставить отметку.",
        reply_markup=keyboard(rows),
    )
    await state.update_data(selected=selected, page=page)
    await state.set_state(AddChat.categories)


def preview(data, items):
    names = [escape(item.name) for item in items if item.id in data["selected"]]
    return (
        "👀 <b>Проверь карточку чата</b>\n\n"
        f"💬 <b>{escape(data['name'])}</b>\n🔗 {escape(data['link'])}\n"
        f"👥 Участников: {format(data['members_count'], ',').replace(',', ' ')}\n"
        f"Активность: {LEVELS[data['level']]}\n"
        f"🌐 Язык: {escape(data['language'])}\n"
        f"📢 Самореклама: {PROMO[data['promo']]}\n\n"
        f"📁 Категории: {', '.join(names)}\n\n"
        "После сохранения ссылка будет видна в каталоге."
    )


@chats_router.callback_query(F.data.startswith("addchat:"))
async def choose(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession):
    q = callback
    data = await state.get_data()
    step = await state.get_state()
    action = q.data.removeprefix("addchat:")
    if q.message.message_id != data.get("prompt_id"):
        return await q.answer(STALE)
    if step == AddChat.language.state and action == "ru":
        await q.answer()
        await q.message.edit_reply_markup(reply_markup=None)
        return await activity(q.message, state, "русский")
    if step == AddChat.activity.state and action in LEVELS:
        await q.answer()
        await q.message.edit_text("6️⃣ <b>В чате разрешена самореклама?</b>",
                                  reply_markup=keyboard([[button(v, k)] for k, v in PROMO.items()]))
        await state.update_data(level=action)
        return await state.set_state(AddChat.promo)
    if step == AddChat.preview.state and action == "restart":
        await q.answer()
        await q.message.edit_reply_markup(reply_markup=None)
        return await start(q.message, state)
    items = await get_all_chat_categories(db_session)
    ids = {cat.id for cat in items}
    selected = [i for i in data.get("selected", []) if i in ids]
    page = data.get("page", 0)
    if not items:
        return await q.answer("Нет доступных категорий. Отмени добавление.", show_alert=True)
    if step == AddChat.promo.state and action in PROMO:
        await state.update_data(promo=action)
    elif step == AddChat.categories.state:
        if action.startswith("cat:") and action[4:].isdigit() and int(action[4:]) in ids:
            key = int(action[4:])
            if key in selected:
                selected.remove(key)
            else:
                selected.append(key)
        elif action == "prev" and page > 0:
            page -= 1
        elif action == "next" and (page + 1) * PAGE < len(items):
            page += 1
        elif action == "all" and len(selected) < len(items):
            selected = [cat.id for cat in items]
        elif action == "clear" and selected:
            selected = []
        elif action == "done":
            if not selected or selected != data["selected"]:
                return await q.answer("Проверь выбор категорий.", show_alert=True)
            await q.answer()
            await q.message.edit_text(
                preview(data, items), disable_web_page_preview=True,
                reply_markup=keyboard([
                    [button("✅ Добавить в каталог", "save")],
                    [button("📁 Изменить категории", "back")],
                    [button("✏️ Заполнить заново", "restart")],
                ]),
            )
            return await state.set_state(AddChat.preview)
        else:
            return await q.answer(STALE)
    elif step == AddChat.preview.state and action == "save":
        if not selected or selected != data["selected"]:
            return await q.answer("Список категорий изменился. Выбери их заново.", show_alert=True)
        await q.answer()
        try:
            if await exists(db_session, data["link"]):
                return await q.message.answer("Чат уже есть в каталоге. Нажми «Заполнить заново» или «Отмена».")
            chat = await create_chat(
                db_session, name=data["name"], link=data["link"], category_ids=selected,
                members_count=data["members_count"], language=data["language"],
                activity_level=ActivityLevels(data["level"]), self_promo_allowed=data["promo"] == "yes",
            )
        except IntegrityError:
            await db_session.rollback()
            return await q.message.answer("Проверь, не добавлен ли чат и доступны ли выбранные категории.")
        except SQLAlchemyError:
            await db_session.rollback()
            logging.exception("Ошибка сохранения чата")
            return await q.message.answer("Не удалось подтвердить сохранение. Проверь каталог перед повтором.")
        if chat is None:
            return await q.message.answer("Категории изменились. Нажми «Изменить категории».")
        await state.clear()
        await q.message.edit_text(f"✅ Чат «{escape(data['name'])}» добавлен в каталог.")
        return await q.message.answer("Главное меню", reply_markup=get_main_admin_keyboard())
    elif step != AddChat.preview.state or action != "back":
        return await q.answer(STALE)
    await q.answer()
    await categories(q, state, items, selected, page)
