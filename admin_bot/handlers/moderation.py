"""Модерация профилей и проектов с проверкой версии карточки."""
import json

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from states import RegRejectedState, ProjSubmitRejectState
from shared.config import config
from shared.keyboards import get_cancel_keyboard, get_main_admin_keyboard
from shared.db.models.ideas import Idea, IdeaProject, IdeaStatus
from shared.db.models.project import Project, ProjectStatus, SubCategory
from shared.db.requests.project_edits import finish_edit
from shared.db.models.user import User, UserStatus
from shared.db.requests.moderation import create_reg_moderation_record, create_proj_moderation_record
from shared.utils.redis import get_redis_client

moderation_router = Router()
moderation_router.message.filter(F.from_user.id == config.admin_user_tg_id)
moderation_router.callback_query.filter(F.from_user.id == config.admin_user_tg_id)
redis_client = get_redis_client()
STALE = "Карточка устарела. Открой «📥 Необработанные заявки»."


async def current_request(
    session: AsyncSession, kind: str, key: int, revision: str,
) -> Project | User | None:
    """Повторно проверяем статус и версию под блокировкой строки."""
    model = Project if kind == "reviewp" else User
    waiting = Project.awaiting_review() if model is Project else User.status == UserStatus.WAIT
    return await session.scalar(select(model).where(
        model.id == key, waiting, literal_column("xmin::text") == revision
    ).with_for_update().execution_options(populate_existing=True))


async def decide_request(
    session: AsyncSession, item: Project | User, reason: str = "",
) -> None:
    """Отказ вступает в силу только вместе с сохранением причины."""
    approved = not reason
    payload = dict(decision="approved" if approved else "rejected", reason=reason)
    author_notice = None
    if isinstance(item, Project) and item.pending_edit:
        payload.update(_type="project_submit", post_battle_edit=True, user_id=item.user_id,
                       project_id=item.id, project_name=item.pending_edit["name"],
                       project_link=item.pending_edit["link"])
        finish_edit(item, approved)
        if not approved:
            await create_proj_moderation_record(session, item.id, reason)
    elif isinstance(item, Project):
        payload.update(_type="project_submit", user_id=item.user_id, project_id=item.id,
                       project_name=item.name, project_link=item.link)
        item.status = ProjectStatus.READY if approved else ProjectStatus.FAIL
        if approved:
            binding = await session.get(IdeaProject, item.id)
            idea = await session.get(Idea, binding.idea) if binding else None
            if idea and idea.status == IdeaStatus.OPEN:
                author_notice = dict(_type="exchange", event="project", user_id=idea.author,
                                     idea=idea.id, project_id=item.id, title=idea.title,
                                     name=item.name, link=item.link)
        else:
            await create_proj_moderation_record(session, item.id, reason)
    else:
        payload.update(_type="registration", user_id=item.id)
        item.status = UserStatus.READY if approved else UserStatus.FAIL
        if not approved:
            await create_reg_moderation_record(session, item.id, reason)

    # Функции записи причины уже фиксируют транзакцию.
    if approved:
        await session.commit()
    events = [json.dumps(payload)]
    if author_notice:
        events.append(json.dumps(author_notice))
    await redis_client.lpush("admin_public_moder_queue", *events)


@moderation_router.callback_query(F.data.startswith("mod_registration_") | F.data.startswith("mod_project_submit_"))
async def old_card(callback: CallbackQuery) -> None:
    """Старые кнопки не содержат номера версии заявки."""
    await callback.answer(STALE, show_alert=True)


@moderation_router.callback_query(StateFilter(None), F.data.startswith("reviewp:") | F.data.startswith("reviewu:"))
async def review_request(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession) -> None:
    kind, action, raw_key, revision = callback.data.split(":")
    key = int(raw_key)
    item = await current_request(db_session, kind, key, revision)
    if not item:
        return await callback.answer(STALE, show_alert=True)

    if action == "reject":
        next_state = ProjSubmitRejectState if kind == "reviewp" else RegRejectedState
        await state.set_data(dict(kind=kind, key=key, revision=revision,
                                  msg_id=callback.message.message_id, msg_text=callback.message.html_text))
        await state.set_state(next_state.waiting_for_reason)
        await callback.answer()
        await callback.message.answer("Напиши причину отказа от 3 до 300 символов.",
                                      reply_markup=get_cancel_keyboard())
        return

    if action != "approve":
        return await callback.answer(STALE)
    if isinstance(item, Project) and item.pending_edit:
        draft = item.pending_edit
        sub = await db_session.get(SubCategory, draft["sub_category_id"])
        if not sub or sub.category_id != draft["category_id"]:
            return await callback.answer("Категория изменилась. Отклони правку.", show_alert=True)
    await decide_request(db_session, item)
    await callback.answer("Одобрено")
    await callback.message.edit_text(callback.message.html_text + "\n\n✅ Одобрено",
                                     parse_mode="HTML", disable_web_page_preview=True)


@moderation_router.message(StateFilter(RegRejectedState.waiting_for_reason,
                                      ProjSubmitRejectState.waiting_for_reason), F.text)
async def rejection_reason(message: Message, state: FSMContext, db_session: AsyncSession) -> None:
    data = await state.get_data()
    reason = message.text.strip()
    if reason in ("❌ Отмена", "/cancel") or "revision" not in data:
        await state.clear()
        notice = "Отменено." if "revision" in data else STALE
        return await message.answer(notice, reply_markup=get_main_admin_keyboard())
    if not 3 <= len(reason) <= 300:
        return await message.answer("Введи от 3 до 300 символов.", reply_markup=get_cancel_keyboard())

    item = await current_request(db_session, data["kind"], data["key"], data["revision"])
    if item is None:
        await state.clear()
        return await message.answer(STALE, reply_markup=get_main_admin_keyboard())
    await decide_request(db_session, item, reason)
    await state.clear()
    await message.answer("Заявка отклонена.", reply_markup=get_main_admin_keyboard())
    await message.bot.edit_message_text(
        text=data["msg_text"] + "\n\n❌ Отклонено", chat_id=message.chat.id,
        message_id=data["msg_id"], parse_mode="HTML", disable_web_page_preview=True,
    )
