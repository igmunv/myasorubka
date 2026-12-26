import texts.common as common

from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from states import RegistrationState

from sqlalchemy.ext.asyncio import AsyncSession

from shared.keyboards import send_cancel_keyboard, get_project_keyboard, get_profile_keyboard, get_go_keyboard, get_registration_button, get_retry_registration_keyboard
from shared.keyboards import ProjectPaginationCallback

from shared.db.models.user import User, UserStatus, UserRole
from shared.db.models.project import ProjectStatus, Project, Category, SubCategory
from shared.db.models.moderation import RegistrationModeration, ProjectsModeration
from shared.db.requests.project import get_user_projects
from shared.db.requests.project_activity import get_project_statistics

import texts.profile as txt

import html


profile_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role == UserRole.DEVELOPER


profile_router.message.filter(IsAllowedUser())
profile_router.callback_query.filter(IsAllowedUser())


@profile_router.message(StateFilter(None), F.text == common.BTN_PROFILE)
async def cmd_profile(message: Message, state: FSMContext, db_session: AsyncSession, user: User):
    await message.answer(
        await txt.get_profile_main_text(user, db_session),
        parse_mode="HTML",
        reply_markup=get_profile_keyboard(user),
        disable_web_page_preview=True
    )


@profile_router.callback_query(StateFilter(None), F.data == "profile_edit")
async def process_butt_profile_edit(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    if user.status == UserStatus.NEW:
        await callback.message.answer(
            txt.REGISTER_FIRST,
            parse_mode="HTML",
            reply_markup=get_registration_button()
        )

    elif user.status == UserStatus.WAIT:
        await callback.message.answer(
            txt.PENDING,
            parse_mode="HTML"
        )

    else:

        await state.set_state(RegistrationState.waiting_for_start)

        await state.update_data(is_edit=True)

        await send_cancel_keyboard(callback.message)
        
        await callback.message.answer(
            txt.EDIT_INTRO,
            parse_mode="HTML",
            reply_markup=get_go_keyboard()
        )

    await callback.answer()



async def format_project_text(project: Project, db_session, total_count, current_index) -> str:

    header = txt.PROJECT_HEADER.format(current=current_index + 1, total=total_count)

    if project.status == ProjectStatus.WAIT: status = txt.STATUS_WAIT
    elif project.status == ProjectStatus.FAIL: status = txt.STATUS_FAIL
    elif project.status == ProjectStatus.READY: status = txt.STATUS_READY
    elif project.status == ProjectStatus.ON_BATTLE: status = txt.STATUS_ON_BATTLE
    elif project.status == ProjectStatus.POST_BATTLE: status = txt.STATUS_POST_BATTLE

    if project.pending_edit is not None:
        status = txt.STATUS_UPDATE_PENDING

    category = await db_session.get(Category, project.category_id)
    category_name = category.name if category else txt.UNKNOWN_CATEGORY

    sub_category = await db_session.get(SubCategory, project.sub_category_id)
    sub_category_name = sub_category.name if sub_category else txt.UNKNOWN_CATEGORY

    views_count, favorites_count = await get_project_statistics(
        session=db_session,
        project_id=project.id,
    )

    TEXT = (
        txt.PROJECT_CARD.format(
            link=html.escape(project.link),
            name=html.escape(project.name),
            subtitle=html.escape(project.subtitle),
            summ=html.escape(project.summ),
            uniq=html.escape(project.uniq),
            category_name=html.escape(category_name),
            sub_category_name=html.escape(sub_category_name),
            views_count=views_count,
            favorites_count=favorites_count,
            status=html.escape(status),
        )
    )

    if project.status == ProjectStatus.FAIL:
        record = await db_session.get(ProjectsModeration, project.id)
        reason_text = record.reason if record else txt.NO_REASON
        TEXT += txt.REJECTION_REASON.format(reason_text=html.escape(reason_text))

    return header + TEXT



@profile_router.callback_query(StateFilter(None), F.data == "profile_projects")
async def process_butt_my_projects(
    callback: types.CallbackQuery,
    db_session: AsyncSession,
) -> None:
    """Открывает первый проект разработчика."""

    projects = await get_user_projects(
        db_session,
        callback.from_user.id,
    )

    # Если проектов нет, оставляем пользователя в текущем меню.
    if not projects:
        await callback.answer(txt.NO_MORE_PROJECTS, show_alert=True)
        return

    current_index = 0
    current_project = projects[current_index]

    text = await format_project_text(
        current_project,
        db_session,
        len(projects),
        current_index=current_index,
    )

    keyboard = get_project_keyboard(
        current_index,
        len(projects),
        current_project.id,
    )

    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )

    await callback.answer()



@profile_router.callback_query(ProjectPaginationCallback.filter())
async def process_pagination(callback: types.CallbackQuery, callback_data: ProjectPaginationCallback, db_session: AsyncSession):
    user_id = callback.from_user.id
    target_index = callback_data.index
    
    # 1. Получаем все актуальные проекты пользователя из базы
    projects = await get_user_projects(db_session, user_id) # Твоя функция выборки
    
    if not projects:
        await callback.answer(txt.NO_MORE_PROJECTS, show_alert=True)
        await callback.message.delete()
        return

    # Защита на случай, если индекс вышел за рамки (например, проект удалили параллельно)
    if target_index >= len(projects):
        target_index = 0
        
    current_project = projects[target_index]
    
    # 2. Формируем новый текст и клавиатуру
    text = await format_project_text(current_project, db_session, len(projects), current_index=target_index)
    keyboard = get_project_keyboard(target_index, len(projects), current_project.id)
    
    # 3. Обновляем сообщение (вместо отправки нового!)
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )
    await callback.answer() # Убираем часики с кнопки


@profile_router.callback_query(StateFilter(None), F.data == "back_to_profile")
async def handle_back_to_profile(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    await callback.message.edit_text(
        await txt.get_profile_main_text(user, db_session),
        parse_mode="HTML",
        reply_markup=get_profile_keyboard(user)
    )