from aiogram import F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

import texts.projects as txt
from texts.projects import PROJECTS_EMPTY, project_info
from keyboards.projects import (
    ProjectCategoryPage,
    ProjectPage,
    get_project_categories_keyboard,
    get_project_view_keyboard,
    get_projects_view_keyboard,
)
from shared.db.models.user import User, UserRole
from shared.db.requests.project import (
    get_all_categories,
    get_subcategories_by_category,
    get_catalog_project,
)
from keyboards.projects import CatalogProjectsPaginationCallback

from keyboards.projects import RandomProject, get_random_project_keyboard
from shared.db.requests.project import get_random_project


projects_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, event: CallbackQuery, user: User) -> bool:
        return user.role != UserRole.NEW


projects_router.callback_query.filter(IsAllowedUser(), StateFilter(None))


@projects_router.callback_query(F.data == "catalog:projects")
async def cmd_projects(callback: CallbackQuery, user: User) -> None:
    """Открывает меню проектов с учётом роли пользователя."""

    await callback.answer()

    await callback.message.edit_text(
        text=(
            txt.PROJECTS_MENU_DEVELOPER
            if user.role == UserRole.DEVELOPER
            else txt.PROJECTS_MENU_USER
        ),
        reply_markup=get_projects_view_keyboard(user.role),
        parse_mode="HTML",
    )


@projects_router.callback_query(F.data.in_({"projects:current", "noop"}))
async def current(callback: CallbackQuery):
    await callback.answer()


@projects_router.callback_query(F.data == "projects:find")
@projects_router.callback_query(ProjectCategoryPage.filter())
async def choose(callback: CallbackQuery, db_session: AsyncSession,
                 callback_data: ProjectCategoryPage | None = None):
    choice = callback_data or ProjectCategoryPage()
    category = choice.category
    if category:
        items = await get_subcategories_by_category(db_session, category)
        title = txt.FIND_PROJECT_SELECT_SUBCATEGORY
    else:
        items = await get_all_categories(db_session)
        title = txt.FIND_PROJECT_SELECT_CATEGORY
    if not items and not category:
        await callback.answer(txt.PROJECT_CATEGORIES_EMPTY)
        return

    keyboard = get_project_categories_keyboard(items, category=category, page=choice.page)
    await callback.answer()
    await callback.message.edit_text(title, reply_markup=keyboard)


@projects_router.callback_query(F.data == "projects:all")
@projects_router.callback_query(ProjectPage.filter())
@projects_router.callback_query(CatalogProjectsPaginationCallback.filter())
async def browse(callback: CallbackQuery, db_session: AsyncSession,
                 callback_data: ProjectPage | CatalogProjectsPaginationCallback | None = None):
    if isinstance(callback_data, CatalogProjectsPaginationCallback):
        page = ProjectPage(index=callback_data.index)
    else:
        page = callback_data or ProjectPage()
    project, index, total = await get_catalog_project(
        session=db_session,
        index=page.index,
        category_id=page.category or None,
        sub_category_id=page.sub or None,
    )
    if project is None:
        notice = txt.PROJECTS_NOT_FOUND if page.category else PROJECTS_EMPTY
        await callback.answer(notice, show_alert=False)
        return
    await callback.answer()
    await callback.message.edit_text(
        text=project_info(project),
        reply_markup=get_project_view_keyboard(page, index, total, project_url=project.link),
        disable_web_page_preview=True,
    )


@projects_router.callback_query(
    StateFilter(None),
    F.data == "projects:random"
)
@projects_router.callback_query(
    StateFilter(None),
    RandomProject.filter()
)
async def random_project(
    callback: CallbackQuery,
    db_session: AsyncSession,
    callback_data: RandomProject | None = None,
):
    exclude_project_id = callback_data.project_id if callback_data else None

    project = await get_random_project(
        session=db_session,
        exclude_project_id=exclude_project_id
    )

    if project is None:
        await callback.answer(
            txt.RANDOM_PROJECT_NO_MORE
            if exclude_project_id is not None
            else txt.RANDOM_PROJECT_EMPTY,
            show_alert=False
        )
        return

    await callback.answer()

    await callback.message.edit_text(
        text=txt.project_info(project),
        reply_markup=get_random_project_keyboard(
            project_id=project.id,
            project_link=project.link
        ),
        disable_web_page_preview=True
    )