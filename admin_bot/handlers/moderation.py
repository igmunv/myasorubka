from shared.db.models.ideas import Idea, IdeaProject
from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from sqlalchemy.ext.asyncio import AsyncSession

import json

from states import RegRejectedState, ProjSubmitRejectState

from shared.config import config
from shared.utils.redis import get_redis_client

from shared.db.models.project import Project, ProjectStatus
from shared.db.models.user import User, UserStatus

from shared.db.requests.moderation import create_reg_moderation_record, create_proj_moderation_record

from aiogram.filters import Filter


moderation_router = Router()


ALLOWED_USER_IDS = [config.admin_user_tg_id]

redis_client = get_redis_client()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.from_user.id in ALLOWED_USER_IDS


moderation_router.message.filter(IsAllowedUser())
moderation_router.callback_query.filter(IsAllowedUser())


@moderation_router.callback_query(F.data.startswith("mod_registration_"))
async def process_reg_moderation_callback(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession):
    action, user_id_str = callback.data.split(":")
    user_id = int(user_id_str)
    
    decision = "approved" if action == "mod_registration_approve" else "rejected"

    # Обновляем статус в базе данных
    user = await db_session.get(User, user_id)
    if user:
        user.status = UserStatus.READY if decision == "approved" else UserStatus.FAIL
        await db_session.commit()

    if decision == "approved":
    
        payload = json.dumps({
            "_type": "registration",
            "user_id": user_id,
            "decision": decision,
            "reason": ""
        })
        await redis_client.lpush("admin_public_moder_queue", payload)

        await state.clear()

        status_text = "✅ Одобрено" if decision == "approved" else "❌ Отклонено"
        await callback.message.edit_text(f"{callback.message.html_text}\n\n<b>Статус: {status_text}</b>", parse_mode="HTML", disable_web_page_preview=True)
        await callback.answer("Решение отправлено!")

    elif decision == "rejected":

        chat_id = callback.message.chat.id
        message_id = callback.message.message_id
        
        await state.set_state(RegRejectedState.waiting_for_reason)
        await state.update_data(user_id=user_id, chat_id=chat_id, msg_id=message_id, msg_text=callback.message.html_text) 

        await callback.message.answer("📝 <b>Напиши причину:</b>", parse_mode="HTML")


@moderation_router.message(RegRejectedState.waiting_for_reason)
async def process_reg_reason(message: Message, state: FSMContext, db_session: AsyncSession):

    if message.text:

        reason = message.text.strip()

        if len(reason) < 3:
            await message.answer("❗️ <b>Слишком коротко (минимум 3 символа)</b>", parse_mode="HTML")

        else:

            user_data = await state.get_data()
            user_id = user_data["user_id"]
            chat_id = user_data["chat_id"]
            msg_id = user_data["msg_id"]
            msg_text = user_data["msg_text"]

            await create_reg_moderation_record(db_session, user_id, reason)

            payload = json.dumps({
                "_type": "registration",
                "user_id": user_id,
                "decision": "rejected",
                "reason": reason
            })
            await redis_client.lpush("admin_public_moder_queue", payload)

            await message.bot.edit_message_text(
                text=f"{msg_text}\n\n<b>Статус: ❌ Отклонено</b>",
                chat_id=chat_id,
                message_id=msg_id,
                reply_markup=None, 
                parse_mode="HTML", 
                disable_web_page_preview=True
            )
            await message.answer("✅ <b>Принято</b>", parse_mode="HTML")

            await state.clear()


@moderation_router.callback_query(F.data.startswith("mod_project_submit_"))
async def process_projsub_moderation_callback(callback: CallbackQuery, state: FSMContext, db_session: AsyncSession):
    action, user_id_str, project_id_str = callback.data.split(":")
    user_id = int(user_id_str)
    project_id = int(project_id_str)
    
    decision = "approved" if action == "mod_project_submit_approve" else "rejected"

    project = await db_session.get(Project, project_id, with_for_update=True)
    if not project or project.user_id != user_id or project.status != ProjectStatus.WAIT:
        return await callback.answer("Заявка уже обработана.")
    if project:
        project.status = ProjectStatus.READY if decision == "approved" else ProjectStatus.FAIL
        await db_session.commit()

        if decision == "approved":

            payload = json.dumps({
                "_type": "project_submit",
                "user_id": user_id,
                "project_id": project_id,
                "project_name": project.name,
                "project_link": project.link,
                "decision": decision,
                "reason": ""
            })
            await redis_client.lpush("admin_public_moder_queue", payload)

            binding = await db_session.get(IdeaProject, project_id)
            if binding:
                idea = await db_session.get(Idea, binding.idea)
                if idea and idea.status == "open":
                    await redis_client.lpush("admin_public_moder_queue", json.dumps(dict(
                        _type="exchange", event="project", user_id=idea.author, idea=idea.id, project_id=project.id,
                        title=idea.title, name=project.name, link=project.link)))

            status_text = "✅ Одобрено" if decision == "approved" else "❌ Отклонено"
            await callback.message.edit_text(f"{callback.message.html_text}\n\n<b>Статус: {status_text}</b>", parse_mode="HTML", disable_web_page_preview=True)
            await callback.answer("Решение отправлено!")

        elif decision == "rejected":

            chat_id = callback.message.chat.id
            message_id = callback.message.message_id
            
            await state.set_state(ProjSubmitRejectState.waiting_for_reason)
            await state.update_data(user_id=user_id, chat_id=chat_id, 
                                    msg_id=message_id, msg_text=callback.message.html_text, 
                                    project_id=project_id, project_name=project.name,
                                    project_link=project.link) 

            await callback.message.answer("📝 <b>Напиши причину:</b>", parse_mode="HTML")


@moderation_router.message(ProjSubmitRejectState.waiting_for_reason)
async def process_projsub_reason(message: Message, state: FSMContext, db_session: AsyncSession):

    if message.text:

        reason = message.text.strip()

        if len(reason) < 3:
            await message.answer("❗️ <b>Слишком коротко (минимум 3 символа)</b>", parse_mode="HTML")

        else:

            user_data = await state.get_data()
            user_id = user_data["user_id"]
            chat_id = user_data["chat_id"]
            msg_id = user_data["msg_id"]
            msg_text = user_data["msg_text"]
            project_id = user_data["project_id"]
            project_name = user_data["project_name"]
            project_link = user_data["project_link"]

            await create_proj_moderation_record(db_session, project_id, reason)

            payload = json.dumps({
                "_type": "project_submit",
                "user_id": user_id,
                "project_id": project_id,
                "project_name": project_name,
                "project_link": project_link,
                "decision": "rejected",
                "reason": reason
            })
            await redis_client.lpush("admin_public_moder_queue", payload)

            await message.bot.edit_message_text(
                text=f"{msg_text}\n\n<b>Статус: ❌ Отклонено</b>",
                chat_id=chat_id,
                message_id=msg_id,
                reply_markup=None, 
                parse_mode="HTML", 
                disable_web_page_preview=True
            )
            await message.answer("✅ <b>Принято</b>", parse_mode="HTML")

            await state.clear()