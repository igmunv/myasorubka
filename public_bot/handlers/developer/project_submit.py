import logging
from sqlalchemy import select
from shared.project_url import link_key
from shared.db.requests.project_edits import duplicate_link
from redis.exceptions import RedisError
from shared.db.requests import ideas as exchange
from shared.db.models.ideas import IdeaProject
from keyboards.ideas import btn, kb, choices
from texts import ideas as it

import texts.common as common
import texts.project_submit as txt

from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter
import html

from shared.keyboards import get_understood_keyboard

from sqlalchemy.ext.asyncio import AsyncSession

from states import ProjectSubmitState

from shared.db.models.user import User, Project, UserStatus, UserRole
from shared.db.models.project import Category, SubCategory, ProjectStatus
from shared.db.requests.project import get_all_categories, get_subcategories_by_category, get_user_projects_count

from shared.utils.redis import get_redis_client

import json

from shared.keyboards import CategoryPagination, SubCategoryPagination, CategorySelect, SubCategorySelect
from shared.keyboards import get_cancel_keyboard, get_categories_keyboard, get_yes_no_keyboard, get_main_keyboard_by_user_role, get_go_keyboard, get_registration_button, get_my_projects_button

from valids import normalize_text, validate_text, normalize_url, validate_project_url


project_submit_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role == UserRole.DEVELOPER


project_submit_router.message.filter(IsAllowedUser())
project_submit_router.callback_query.filter(IsAllowedUser())


redis_client = get_redis_client()


MAX_PROJ_NAME_SIZE = 20
MIN_PROJ_NAME_SIZE = 3

MAX_PROJ_SUBTITLE_SIZE = 50
MIN_PROJ_SUBTITLE_SIZE = 5

MAX_PROJ_SUMM_SIZE = 160
MIN_PROJ_SUMM_SIZE = 20

MAX_PROJ_UNIQ_SIZE = 160
MIN_PROJ_UNIQ_SIZE = 20

ITEMS_PER_PAGE = 4


@project_submit_router.message(ProjectSubmitState(), F.text == common.BTN_CANCEL)
async def cmd_cancel(message: Message, state: FSMContext, user: User):

    user_data = await state.get_data()
    submit_type = user_data["submit_type"]
    await state.clear()

    if submit_type == "new":
        await message.answer(
            txt.CANCEL_SUBMISSION,
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )
    elif submit_type == "fix":
        await message.answer(
            txt.CANCEL_EDIT,
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )


@project_submit_router.message(ProjectSubmitState.waiting_for_intro)
async def fallback_waiting_for_intro(message: Message):
    await message.answer(
        txt.WAITING_FOR_INTRO,
        parse_mode="HTML"
    )


@project_submit_router.message(ProjectSubmitState.waiting_for_start)
async def fallback_waiting_for_start(message: Message):
    await message.answer(
        txt.WAITING_FOR_START,
        parse_mode="HTML"
    )   


@project_submit_router.message(StateFilter(None), F.text == common.BTN_SUBMIT_PROJECT)
async def cmd_send_project(message: Message, state: FSMContext, db_session: AsyncSession, user: User):
    
    if user.status == UserStatus.READY:

        user_project_count = await get_user_projects_count(db_session, user_id=message.from_user.id)

        if user_project_count >= 3:
                
            await message.answer(
                txt.SLOTS_FULL,
                parse_mode="HTML",
                reply_markup=get_my_projects_button()
            )

        else:
            await state.set_state(ProjectSubmitState.waiting_for_intro)
            await state.update_data(submit_type="new")

            await message.answer(
                common.CANCEL_HINT,
                parse_mode="HTML",
                reply_markup=get_cancel_keyboard()
            )

            await message.answer(
                txt.INTRO.format(slots=3 - user_project_count),
                parse_mode="HTML",
                reply_markup=get_understood_keyboard()
            )

    elif user.status == UserStatus.WAIT:
        await message.answer(
            txt.PROFILE_PENDING,
            parse_mode="HTML"
        )

    elif user.status == UserStatus.FAIL:

        await message.answer(
            txt.REGISTRATION_REQUIRED,
            parse_mode="HTML",
            reply_markup=get_registration_button()
        )
        
    else:
        
        await message.answer(
            txt.CREATE_PROFILE,
            parse_mode="HTML",
            reply_markup=get_registration_button()
        )


@project_submit_router.callback_query(
    ProjectSubmitState.waiting_for_intro,
    F.data == "project_intro_confirm"
)
async def process_intro_confirm(
    callback: types.CallbackQuery,
    state: FSMContext
):
    await state.set_state(ProjectSubmitState.waiting_for_start)

    await callback.message.edit_reply_markup(reply_markup=None)

    await callback.message.answer(
        txt.NOTICE,
        parse_mode="HTML",
        reply_markup=get_go_keyboard(),
        disable_web_page_preview=True
    )

    await callback.answer()



@project_submit_router.callback_query(ProjectSubmitState.waiting_for_start, F.data == "go")
async def process_go(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):
    await state.set_state(ProjectSubmitState.waiting_for_category)

    categories = await get_all_categories(session=db_session);
                
    keyboard = get_categories_keyboard(
        categories=categories, page=0, items_per_page=ITEMS_PER_PAGE
    )
    
    await callback.message.answer(txt.ASK_CATEGORY, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


# 2. Обработка переключения страниц (пагинация)
@project_submit_router.callback_query(CategoryPagination.filter(), ProjectSubmitState.waiting_for_category)
async def process_category_pagination(
    callback: types.CallbackQuery, callback_data: CategoryPagination, db_session: AsyncSession
):
    categories = await get_all_categories(session=db_session);
    target_page = callback_data.page

    keyboard = get_categories_keyboard(
        categories=categories, page=target_page, items_per_page=ITEMS_PER_PAGE
    )

    # Обновляем клавиатуру у существующего сообщения
    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()


# 2. Обработка переключения страниц (пагинация)
@project_submit_router.callback_query(SubCategoryPagination.filter(), ProjectSubmitState.waiting_for_sub_category)
async def process_sub_category_pagination(
    callback: types.CallbackQuery, callback_data: SubCategoryPagination, db_session: AsyncSession, state: FSMContext
):

    user_data = await state.get_data()
    category_id = user_data['category_id']
    
    subcategories = await get_subcategories_by_category(category_id=category_id, session=db_session);
    target_page = callback_data.page

    keyboard = get_categories_keyboard(
        categories=subcategories, page=target_page, items_per_page=ITEMS_PER_PAGE, is_subcat=True
    )

    # Обновляем клавиатуру у существующего сообщения
    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()


# 3. Заглушка для неактивных кнопок (например, счетчика страниц)
@project_submit_router.callback_query(F.data == "noop")
async def process_noop(callback: types.CallbackQuery):
    await callback.answer()


@project_submit_router.callback_query(
    StateFilter(
    ProjectSubmitState.waiting_for_category, 
    ProjectSubmitState.waiting_for_sub_category
    ), 
    F.data == "no_category_chosen")
async def process_no_category(callback: types.CallbackQuery, state: FSMContext, user: User):
    await state.clear()

    await callback.message.delete()
    await callback.message.answer(
        txt.CATEGORY_MISSING,
        parse_mode="HTML",
        reply_markup=get_main_keyboard_by_user_role(user)
    )
    await callback.answer()


# 4. Обработка клика по конкретной категории
@project_submit_router.callback_query(ProjectSubmitState.waiting_for_category, CategorySelect.filter())
async def process_category_select(
    callback: types.CallbackQuery, callback_data: CategorySelect, db_session: AsyncSession, state: FSMContext
):
    category_id = callback_data.id
    category = await db_session.get(Category, category_id)

    await state.update_data(category_id=category_id, category_name=category.name)
    await state.set_state(ProjectSubmitState.waiting_for_category_confirm)

    await callback.message.edit_text(txt.CONFIRM_CATEGORY.format(name=category.name, desc=category.desc), 
                         reply_markup=get_yes_no_keyboard(), parse_mode="HTML")
    await callback.answer()


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_category_confirm, F.data == "confirm_yes")
async def process_yes_category_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    user_data = await state.get_data()
    category_name = user_data['category_name']
    category_id = user_data['category_id']

    await callback.message.edit_text(txt.CATEGORY_SELECTED.format(category_name=category_name), 
                                    parse_mode="HTML")
    await callback.answer()

    await state.set_state(ProjectSubmitState.waiting_for_sub_category)

    subcategories = await get_subcategories_by_category(category_id=category_id, session=db_session);
    
    keyboard = get_categories_keyboard(
        categories=subcategories, page=0, items_per_page=ITEMS_PER_PAGE, is_subcat=True
    )
    
    await callback.message.answer(txt.ASK_SUBCATEGORY, reply_markup=keyboard, parse_mode="HTML")


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_category_confirm, F.data == "confirm_no")
async def process_no_category_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    await state.set_state(ProjectSubmitState.waiting_for_category)

    categories = await get_all_categories(session=db_session);
                
    keyboard = get_categories_keyboard(
        categories=categories, page=0, items_per_page=ITEMS_PER_PAGE
    )
            
    await callback.message.edit_text(txt.RETRY_CATEGORY, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_sub_category, SubCategorySelect.filter())
async def process_sub_category_select(
    callback: types.CallbackQuery, callback_data: SubCategorySelect, db_session: AsyncSession, state: FSMContext
):
    sub_category_id = callback_data.id
    sub_category = await db_session.get(SubCategory, sub_category_id)

    await state.update_data(sub_category_id=sub_category_id, sub_category_name=sub_category.name)
    await state.set_state(ProjectSubmitState.waiting_for_sub_category_confirm)

    await callback.message.edit_text(txt.CONFIRM_SUBCATEGORY.format(name=sub_category.name, desc=sub_category.desc), 
                         reply_markup=get_yes_no_keyboard(), parse_mode="HTML")
    await callback.answer()


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_sub_category_confirm, F.data == "confirm_yes")
async def process_yes_sub_category_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    user_data = await state.get_data()
    sub_category_name = user_data['sub_category_name']

    await callback.message.edit_text(txt.SUBCATEGORY_SELECTED.format(sub_category_name=sub_category_name), 
                                    parse_mode="HTML")
    await callback.answer()

    await state.set_state(ProjectSubmitState.waiting_for_name)

    await callback.message.answer(
        txt.ASK_NAME,
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_sub_category_confirm, F.data == "confirm_no")
async def process_no_sub_category_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    user_data = await state.get_data()
    category_id = user_data['category_id']

    await state.set_state(ProjectSubmitState.waiting_for_sub_category)
    
    subcategories = await get_subcategories_by_category(category_id=category_id, session=db_session);
        
    keyboard = get_categories_keyboard(
        categories=subcategories, page=0, items_per_page=ITEMS_PER_PAGE, is_subcat=True
    )
            
    await callback.message.edit_text(txt.RETRY_SUBCATEGORY, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()
    



@project_submit_router.message(ProjectSubmitState.waiting_for_name)
async def process_name(message: Message, state: FSMContext):

    if not message.text:
        await message.answer(txt.MISSING_NAME,
                            parse_mode="HTML")
        return
    
    clean_text = normalize_text(message.text, capitalize_leading_ru=False, ensure_trailing_dot=False)
    error_reason = validate_text(clean_text, MIN_PROJ_NAME_SIZE, MAX_PROJ_NAME_SIZE)

    if error_reason:
        await message.answer(
            common.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML")
        return

    await state.update_data(name=clean_text)
    await state.set_state(ProjectSubmitState.waiting_for_link)
    await message.answer(txt.ASK_LINK,
                        parse_mode="HTML")


@project_submit_router.message(ProjectSubmitState.waiting_for_link)
async def process_link(message: Message, state: FSMContext, db_session: AsyncSession):
    if not message.text:
        await message.answer(
            txt.MISSING_LINK,
            parse_mode="HTML",
        )
        return

    normalized_url = normalize_url(message.text)
    error_reason = validate_project_url(normalized_url)

    if error_reason:
        await message.answer(
            common.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML",
        )
        return

    draft = await state.get_data()
    exclude = draft.get("project_id") if draft["submit_type"] == "fix" else None
    if await duplicate_link(db_session, normalized_url, exclude):
        return await message.answer(txt.DUPLICATE_LINK)
    await state.update_data(link=normalized_url)
    await state.set_state(ProjectSubmitState.waiting_for_subtitle)
    await message.answer(
        txt.ASK_SUBTITLE,
        parse_mode="HTML",
    )


@project_submit_router.message(ProjectSubmitState.waiting_for_subtitle)
async def process_subtitle(message: Message, state: FSMContext):

    if not message.text:
        await message.answer(
            txt.MISSING_SUBTITLE,
            parse_mode="HTML")
        return

    clean_text = normalize_text(message.text, ensure_trailing_dot=False)
    error_reason = validate_text(clean_text, MIN_PROJ_SUBTITLE_SIZE, MAX_PROJ_SUBTITLE_SIZE)

    if error_reason:
        await message.answer(
            common.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML")
        return
    
    await state.update_data(subtitle=clean_text)
    await state.set_state(ProjectSubmitState.waiting_for_summary)
    await message.answer(txt.ASK_SUMMARY,
                            parse_mode="HTML")


@project_submit_router.message(ProjectSubmitState.waiting_for_summary)
async def process_summary(message: Message, state: FSMContext, db_session: AsyncSession):

    if not message.text:
        await message.answer(
            txt.MISSING_TEXT,
            parse_mode="HTML")
        return

    clean_text = normalize_text(message.text)
    error_reason = validate_text(clean_text, MIN_PROJ_SUMM_SIZE, MAX_PROJ_SUMM_SIZE)

    if error_reason:
        await message.answer(
            common.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML")
        return

    await state.update_data(summ=clean_text)
    await state.set_state(ProjectSubmitState.waiting_for_uniq)
    await message.answer(txt.ASK_UNIQUENESS,
                parse_mode="HTML")


@project_submit_router.message(ProjectSubmitState.waiting_for_uniq)
async def process_uniq(message: Message, state: FSMContext, db_session: AsyncSession):

    if not message.text:
        await message.answer(
            txt.MISSING_TEXT,
            parse_mode="HTML")
        return

    clean_text = normalize_text(message.text)
    error_reason = validate_text(clean_text, MIN_PROJ_UNIQ_SIZE, MAX_PROJ_UNIQ_SIZE)

    if error_reason:
        await message.answer(
            common.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML")
        return

    await state.update_data(uniq=clean_text)
    await state.set_state(ProjectSubmitState.waiting_for_check)

    user_data = await state.get_data()
    name = user_data["name"]
    link = user_data["link"]
    subtitle = user_data["subtitle"]
    summ = user_data["summ"]

    await message.answer(
                        txt.PREVIEW.format(
                            link=html.escape(link),
                            name=html.escape(name),
                            subtitle=html.escape(subtitle),
                            summ=html.escape(summ),
                            uniq=html.escape(clean_text),
                        ),
                        parse_mode="HTML", disable_web_page_preview=True, reply_markup=get_yes_no_keyboard())


@project_submit_router.callback_query(ProjectSubmitState.waiting_for_check, F.data == "confirm_yes")
async def process_yes_check_confirm(
    callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User,
) -> None:
    """Новая заявка и редактирование проходят один шаг выбора идеи."""
    draft = await state.get_data()
    editing_id = draft["project_id"] if draft["submit_type"] == "fix" else None
    if draft.get("post_battle"):
        return await save_project(callback, state, db_session, user, None)
    if await exchange.available(db_session, user.id, editing_id):
        await state.set_state(ProjectSubmitState.idea)
        await state.update_data(idea_prompt=callback.message.message_id)
        await callback.message.edit_text(it.ASK, reply_markup=kb(
            [btn(common.BTN_YES, "pickpage:0"), btn(common.BTN_NO, "pick:0")]))
        return await callback.answer()

    # Если автор уже закрыл идею, правка текста не должна стирать связь молча.
    previous_idea = None
    if editing_id is not None:
        project = await db_session.get(Project, editing_id)
        if project and project.user_id == user.id and project.status == ProjectStatus.READY:
            binding = await db_session.get(IdeaProject, editing_id)
            if binding:
                previous_idea = binding.idea
    await save_project(callback, state, db_session, user, previous_idea)


@project_submit_router.callback_query(ProjectSubmitState.idea, F.data.startswith("ideas:pick"))
async def choose_idea(
    callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User,
) -> None:
    """При перелистывании и подтверждении применяем те же ограничения, что при входе."""
    draft = await state.get_data()
    editing_id = draft["project_id"] if draft["submit_type"] == "fix" else None
    if draft.get("idea_prompt") != callback.message.message_id:
        return await callback.answer(it.STALE)
    _, action, number = callback.data.split(":")
    number = int(number)
    if action == "pickpage":
        items = await exchange.available(db_session, user.id, editing_id)
        markup = choices(items, "pick", number, btn(common.BTN_NO, "pick:0"))
        await callback.message.edit_text(it.PICK if items else it.EMPTY, reply_markup=markup)
        return await callback.answer()
    if number:
        if not await exchange.active(db_session, number) or number not in {
                item.id for item in await exchange.available(db_session, user.id, editing_id)}:
            return await callback.answer(it.STALE)
    await save_project(callback, state, db_session, user, number or None)


async def save_project(
    callback: types.CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession,
    user: User,
    idea_id: int | None,
) -> None:
    """Сохраняем проект и выбранную связь одной транзакцией."""
    await db_session.execute(select(User.id).where(User.id == user.id).with_for_update())
    user_project_count = await get_user_projects_count(db_session, user_id=callback.from_user.id)

    user_data = await state.get_data()
    submit_type = user_data["submit_type"]
    
    if submit_type == "new" and user_project_count >= 3:

        await state.clear()

        await callback.message.delete()
            
        await callback.message.answer(
            txt.SLOTS_FULL,
            parse_mode="HTML",
            reply_markup=get_my_projects_button()
        )
        await callback.answer()
        return

    name = user_data["name"]
    link = user_data["link"]
    subtitle = user_data["subtitle"]
    summ = user_data["summ"]
    uniq = user_data["uniq"]

    cat_id = user_data["category_id"]
    scat_id = user_data["sub_category_id"]

    cat = user_data["category_name"]
    scat = user_data["sub_category_name"]

    post_battle = False
    exclude = user_data.get("project_id") if submit_type == "fix" else None
    if await duplicate_link(db_session, link, exclude, reserve=True):
        await state.set_state(ProjectSubmitState.waiting_for_link)
        await callback.message.edit_text(txt.DUPLICATE_LINK)
        return await callback.answer()

    if submit_type == "fix":

        project_id = user_data["project_id"]

        project = await db_session.get(Project, project_id, with_for_update=True, populate_existing=True)

        if (not project or project.user_id != callback.from_user.id
                or project.pending_edit is not None
                or project.status not in (ProjectStatus.FAIL, ProjectStatus.READY, ProjectStatus.POST_BATTLE)
                or (project.status == ProjectStatus.POST_BATTLE) != bool(user_data.get("post_battle"))):
            await state.clear()
            await callback.message.answer(txt.ERROR, reply_markup=get_main_keyboard_by_user_role(user))
            return
        
        post_battle = project.status == ProjectStatus.POST_BATTLE
        fields = dict(name=name, link=link, subtitle=subtitle, summ=summ, uniq=uniq,
                      category_id=cat_id, sub_category_id=scat_id)
        if post_battle:
            project.pending_edit = fields
            project.pending_key = link_key(link)
        else:
            for field, value in fields.items():
                setattr(project, field, value)
            project.status = ProjectStatus.WAIT
        await db_session.flush()

    elif submit_type == "new":

        project = Project(
            name=name,
            link=link,
            subtitle=subtitle,
            summ=summ,
            uniq=uniq,
            status=ProjectStatus.WAIT,
            category_id=cat_id,
            sub_category_id=scat_id,
            user_id=callback.from_user.id
        )
        db_session.add(project)

        await db_session.flush()

        await db_session.refresh(project)

        project_id = project.id

    else:
        await callback.message.answer(txt.SCENARIO_ERROR, reply_markup=get_main_keyboard_by_user_role(user))
        await state.clear()
        await callback.answer()
        return

    if not post_battle:
        # Ответ «Нет» должен снять старую связь до отправки заявки модератору.
        binding = await db_session.get(IdeaProject, project_id)
        if binding is not None:
            if idea_id is None:
                await db_session.delete(binding)
            else:
                binding.idea = idea_id
        elif idea_id is not None:
            db_session.add(IdeaProject(project=project_id, idea=idea_id))

    # Проект и связь фиксируются вместе до очистки FSM и публикации в Redis.
    await db_session.commit()
    await state.clear()

    payload = json.dumps({
        "_type": "project_submit",
        "user_id": callback.from_user.id,
        "username": callback.from_user.username,
        "project_id": project_id,
        "name": name,
        "link": link,
        "subtitle": subtitle,
        "summ": summ,
        "uniq": uniq,
        "cat": cat,
        "scat": scat
    })
    try:
        await redis_client.lpush("public_admin_moder_queue", payload)
    except RedisError:
        # Заявка доступна администратору в PostgreSQL. Повторять подачу не нужно.
        logging.exception("Не удалось поставить проект %s в очередь модерации", project_id)

    await callback.message.delete()

    await callback.message.answer(
        txt.EDIT_SUBMITTED if post_battle else txt.SUBMITTED,
        parse_mode="HTML",
        reply_markup=get_main_keyboard_by_user_role(user)
    )

    await callback.answer()



@project_submit_router.callback_query(ProjectSubmitState.waiting_for_check, F.data == "confirm_no")
async def process_no_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession):

    await callback.message.edit_text(txt.RETRY,
                                    parse_mode="HTML")

    await state.set_state(ProjectSubmitState.waiting_for_name)
    
    await callback.message.answer(
        txt.ASK_NAME,
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )

    await callback.answer()


@project_submit_router.callback_query(StateFilter(None), F.data.startswith("project_fix:"))
async def process_project_fix(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    project_id = int(callback.data.split(":")[1])
    project = await db_session.get(Project, project_id)

    if not project or project.user_id != callback.from_user.id:
        await callback.answer(txt.PROJECT_NOT_FOUND, show_alert=True)
        return

    if project.pending_edit is not None:
        return await callback.answer(txt.PENDING_UPDATE, show_alert=True)

    if project.status in (ProjectStatus.FAIL, ProjectStatus.READY, ProjectStatus.POST_BATTLE):
        post_battle = project.status == ProjectStatus.POST_BATTLE
        if post_battle:
            await callback.message.answer(txt.EDIT_POST_BATTLE, parse_mode="HTML")

        await state.set_state(ProjectSubmitState.waiting_for_category)

        await state.update_data(submit_type="fix", project_id=project_id, post_battle=post_battle)
        
        categories = await get_all_categories(session=db_session);
                    
        keyboard = get_categories_keyboard(
            categories=categories, page=0, items_per_page=ITEMS_PER_PAGE
        )

        await callback.message.answer(
            common.CANCEL_HINT,
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard()
        )
        
        await callback.message.answer(txt.ASK_CATEGORY, reply_markup=keyboard, parse_mode="HTML")

    elif project.status == ProjectStatus.WAIT:
        await callback.message.answer(
            txt.EDIT_PENDING,
            parse_mode="HTML"
        )

    elif project.status == ProjectStatus.ON_BATTLE:
        await callback.message.answer(
            txt.EDIT_ON_BATTLE,
            parse_mode="HTML"
        )

    else:
        await callback.message.answer(
            txt.EDIT_ERROR,
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )

    await callback.answer()