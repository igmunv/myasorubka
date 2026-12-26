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

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup

from keyboards.projects import (
    FavoritePage,
    ProjectFavoriteCallback,
    get_favorite_button,
)

from shared.db.models.project import Project

from shared.db.requests.project_activity import (
    register_project_view,
    is_project_favorite,
    add_project_to_favorites,
    remove_project_from_favorites,
    get_favorite_project,
)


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


async def show_project_card(
    callback: CallbackQuery,
    db_session: AsyncSession,
    project: Project,
    page: ProjectPage | FavoritePage | None = None,
    index: int = 0,
    total: int = 1,
) -> None:
    """Показывает карточку проекта и регистрирует просмотр."""

    user_id = callback.from_user.id

    is_favorite = (
        True
        if isinstance(page, FavoritePage)
        else await is_project_favorite(
            session=db_session,
            user_id=user_id,
            project_id=project.id,
        )
    )

    if page is None:
        keyboard = get_random_project_keyboard(
            project_id=project.id,
            project_link=project.link,
            is_favorite=is_favorite,
        )
    else:
        keyboard = get_project_view_keyboard(
            page=page,
            index=index,
            total=total,
            project_url=project.link,
            project_id=project.id,
            is_favorite=is_favorite,
        )

    await callback.message.edit_text(
        text=txt.project_info(project),
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )

    await register_project_view(
        session=db_session,
        user_id=user_id,
        project=project,
    )


@projects_router.callback_query(F.data == "projects:all")
@projects_router.callback_query(ProjectPage.filter())
@projects_router.callback_query(CatalogProjectsPaginationCallback.filter())
async def browse(
    callback: CallbackQuery,
    db_session: AsyncSession,
    callback_data: ProjectPage | CatalogProjectsPaginationCallback | None = None,
):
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
        notice = (
            txt.PROJECTS_NOT_FOUND
            if page.category
            else txt.PROJECTS_EMPTY
        )

        await callback.answer(notice)
        return

    await callback.answer()

    await show_project_card(
        callback=callback,
        db_session=db_session,
        project=project,
        page=page,
        index=index,
        total=total,
    )


@projects_router.callback_query(F.data == "projects:random")
@projects_router.callback_query(RandomProject.filter())
async def random_project(
    callback: CallbackQuery,
    db_session: AsyncSession,
    callback_data: RandomProject | None = None,
):
    exclude_project_id = (
        callback_data.project_id if callback_data else None
    )

    project = await get_random_project(
        session=db_session,
        exclude_project_id=exclude_project_id,
    )

    if project is None:
        await callback.answer(
            txt.RANDOM_PROJECT_NO_MORE
            if exclude_project_id is not None
            else txt.RANDOM_PROJECT_EMPTY,
        )
        return

    await callback.answer()

    await show_project_card(
        callback=callback,
        db_session=db_session,
        project=project,
    )


async def show_favorites(
    callback: CallbackQuery,
    db_session: AsyncSession,
    user: User,
    index: int = 0,
    after_removal: bool = False,
) -> None:
    """Отображает избранные проекты пользователя."""

    project, index, total = await get_favorite_project(
        session=db_session,
        user_id=callback.from_user.id,
        index=index,
    )

    if project is None:
        if after_removal:
            await callback.message.edit_text(
                text=(
                    txt.PROJECTS_MENU_DEVELOPER
                    if user.role == UserRole.DEVELOPER
                    else txt.PROJECTS_MENU_USER
                ),
                reply_markup=get_projects_view_keyboard(user.role),
                parse_mode="HTML",
            )
        else:
            await callback.answer(
                txt.FAVORITES_EMPTY,
                show_alert=True,
            )

        return

    if not after_removal:
        await callback.answer()

    await show_project_card(
        callback=callback,
        db_session=db_session,
        project=project,
        page=FavoritePage(index=index),
        index=index,
        total=total,
    )


@projects_router.callback_query(FavoritePage.filter())
async def browse_favorites(
    callback: CallbackQuery,
    callback_data: FavoritePage,
    db_session: AsyncSession,
    user: User,
):
    await show_favorites(
        callback=callback,
        db_session=db_session,
        user=user,
        index=callback_data.index,
    )


@projects_router.callback_query(ProjectFavoriteCallback.filter())
async def process_project_favorite(
    callback: CallbackQuery,
    callback_data: ProjectFavoriteCallback,
    db_session: AsyncSession,
    user: User,
):
    user_id = callback.from_user.id
    project_id = callback_data.project_id

    if callback_data.add:
        success = await add_project_to_favorites(
            session=db_session,
            user_id=user_id,
            project_id=project_id,
        )

        if not success:
            await callback.answer(
                txt.PROJECT_UNAVAILABLE,
                show_alert=True,
            )
            return

        await callback.answer(txt.FAVORITE_ADDED)

    else:
        await remove_project_from_favorites(
            session=db_session,
            user_id=user_id,
            project_id=project_id,
        )

        await callback.answer(txt.FAVORITE_REMOVED)

    # Удаление из раздела избранного.
    if callback_data.favorite_index >= 0 and not callback_data.add:
        await show_favorites(
            callback=callback,
            db_session=db_session,
            user=user,
            index=callback_data.favorite_index,
            after_removal=True,
        )
        return

    # В обычном каталоге меняем только сердечко.
    markup = callback.message.reply_markup

    if markup is None:
        return

    new_button = get_favorite_button(
        project_id=project_id,
        is_favorite=callback_data.add,
    )

    keyboard = [
        [
            new_button
            if button.callback_data == callback.data
            else button
            for button in row
        ]
        for row in markup.inline_keyboard
    ]

    try:
        await callback.message.edit_reply_markup(
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=keyboard,
            )
        )

    except TelegramBadRequest as error:
        if "message is not modified" not in error.message.lower():
            raise