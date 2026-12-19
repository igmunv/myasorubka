"""Ручная выдача ожидающих заявок из PostgreSQL."""
import html
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select, literal_column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .ideas import moderation_form
from messages import send_user_reg_approval_form, send_project_approval_form
from shared.config import config
from shared.db.models.ideas import Idea, IdeaPost, IdeaPostStatus, IdeaProject, IdeaStatus
from shared.db.models.project import Project, Category, SubCategory
from shared.db.models.user import User, UserStatus

getters_router = Router()
getters_router.message.filter(F.from_user.id == config.admin_user_tg_id, F.chat.type == "private")
getters_router.callback_query.filter(F.from_user.id == config.admin_user_tg_id)

LABELS = {
    "profile": "Профили", "project": "Проекты", "idea": "Идеи",
    "note": "Дополнения", "link": "Решения",
}


def waiting(kind: str):
    """Один набор условий для счётчика и выдачи первой заявки."""
    if kind == "profile":
        return select(User.id).where(User.status == UserStatus.WAIT).order_by(User.created_at, User.id)
    if kind == "project":
        return select(Project.id).where(Project.awaiting_review()).order_by(Project.created_at, Project.id)
    if kind == "idea":
        return select(Idea.id).where(Idea.status == IdeaStatus.WAIT).order_by(Idea.id)
    return select(IdeaPost.id).where(
        IdeaPost.kind == kind, IdeaPost.status == IdeaPostStatus.WAIT
    ).order_by(IdeaPost.id)


async def dashboard(session: AsyncSession) -> InlineKeyboardMarkup:
    """Считаем заявки всех типов за один запрос."""
    counts = await session.execute(select(*[
        select(func.count()).select_from(waiting(kind).order_by(None).subquery()).scalar_subquery()
        for kind in LABELS
    ]))
    rows = [[InlineKeyboardButton(text=f"{LABELS[kind]} · {count}", callback_data=f"pending:{kind}")]
            for kind, count in zip(LABELS, counts.one())]
    rows.append([InlineKeyboardButton(text="🔄 Обновить", callback_data="pending:refresh")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def deliver(bot: Bot, session: AsyncSession, kind: str, key: int) -> bool:
    """Ручной и фоновый маршруты показывают одну версию заявки и привязки."""
    if kind in ("idea", "note", "link"):
        await moderation_form(bot, {"kind": kind, "id": key})
        return True

    # xmin меняется при повторной отправке даже с теми же данными.
    version = literal_column("xmin::text")
    if kind == "profile":
        result = await session.execute(select(User, version).where(User.id == key, User.status == UserStatus.WAIT))
        row = result.first()
        if not row:
            return False
        user, revision = row
        await send_user_reg_approval_form(bot, config.admin_user_tg_id, user.id, user.name or "",
                                          user.portfolio or "", user.about or "", revision)
    else:
        result = await session.execute(select(Project, version).options(
            selectinload(Project.category), selectinload(Project.sub_category)
        ).where(Project.id == key, Project.awaiting_review()))
        row = result.first()
        if not row:
            return False
        project, revision = row
        binding = await session.get(IdeaProject, project.id)
        idea = await session.get(Idea, binding.idea) if binding else None
        draft = project.pending_edit
        previous = ""
        category, sub = project.category, project.sub_category
        if draft:
            category = await session.get(Category, draft["category_id"])
            sub = await session.get(SubCategory, draft["sub_category_id"])
            previous = (
                "🏁 <b>Редактирование проекта после батла</b>\n\n"
                "⚠️ <b>Проверь, что автор обновляет существующий проект, "
                "а не заменяет его другим!</b>\n\n"
                "📌 <b>Текущая версия проекта</b>\n\n"
                "<blockquote>"
                f"🔢 <b>{html.escape(project.name)} — {html.escape(project.subtitle)}</b>\n"
                f"🔗 <b>Ссылка:</b> {html.escape(project.link)}\n\n"
                f"👉 <b>Суть:</b> {html.escape(project.summ)}\n"
                f"🔥 <b>Почему круто:</b> {html.escape(project.uniq)}\n\n"
                f"📁 <b>Категория:</b> {html.escape(project.category.name)}\n"
                f"🏷️ <b>Подкатегория:</b> {html.escape(project.sub_category.name)}"
                "</blockquote>\n\n"
                "✏️ <b>Обновлённая версия проекта</b>\n\n"
                f"🔗 <b>Ссылка:</b> {html.escape(draft['link'])}\n"
            )
        card = draft or vars(project)
        same_name = await session.scalar(select(Project.id).where(
            Project.id != project.id, Project.user_id == project.user_id,
            func.lower(func.trim(Project.name)) == card["name"].strip().lower()
        ).limit(1))
        if same_name:
            previous = f"⚠️ У автора есть одноимённый проект №{same_name}. Проверь дубликат.\n" + previous
        await send_project_approval_form(
            bot, config.admin_user_tg_id, project.user_id, project.id, card["link"], card["name"],
            card["subtitle"], card["summ"], card["uniq"],
            category.name if category else "Удалена",
            sub.name if sub else "Удалена",
            idea, revision, previous,
        )
    return True


@getters_router.message(StateFilter(None), F.text == "📥 Необработанные заявки")
async def open_dashboard(message: Message, db_session: AsyncSession) -> None:
    await message.answer("Выбери раздел, чтобы открыть первую заявку на проверке.",
                         reply_markup=await dashboard(db_session))


@getters_router.callback_query(StateFilter(None), F.data.startswith("pending:"))
async def show_pending(callback: CallbackQuery, db_session: AsyncSession) -> None:
    kind = callback.data.split(":")[-1]
    notice = "Список обновлён"
    if kind in LABELS:
        key = await db_session.scalar(waiting(kind).limit(1))
        sent = key is not None and await deliver(callback.bot, db_session, kind, key)
        notice = "Заявка открыта" if sent else "Нет заявок на проверке"
    await callback.answer(notice)
    markup = await dashboard(db_session)
    if callback.message.reply_markup.model_dump(exclude_none=True) != markup.model_dump(exclude_none=True):
        await callback.message.edit_reply_markup(reply_markup=markup)
