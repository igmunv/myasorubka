import texts.common as common

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import texts.projects as txt

from shared.db.models.user import UserRole

PAGE_SIZE = 4


class ProjectCategoryPage(CallbackData, prefix="pcat"):
    category: int = 0
    page: int = 0


class ProjectPage(CallbackData, prefix="pview"):
    category: int = 0
    sub: int = 0
    index: int = 0


class FavoritePage(CallbackData, prefix="fav_page"):
    index: int = 0


class ProjectFavoriteCallback(CallbackData, prefix="proj_fav"):
    project_id: int
    add: bool
    favorite_index: int = -1


def get_favorite_button(
    project_id: int,
    is_favorite: bool,
    favorite_index: int = -1,
) -> InlineKeyboardButton:
    """Создаёт кнопку добавления или удаления из избранного."""

    return InlineKeyboardButton(
        text=(
            txt.BTN_REMOVE_FAVORITE
            if is_favorite
            else txt.BTN_ADD_FAVORITE
        ),
        callback_data=ProjectFavoriteCallback(
            project_id=project_id,
            add=not is_favorite,
            favorite_index=favorite_index,
        ).pack(),
    )


def get_projects_view_keyboard(
    user_role: UserRole,
) -> InlineKeyboardMarkup:
    """Возвращает меню проектов с учётом роли пользователя."""

    builder = InlineKeyboardBuilder()

    builder.button(
        text=txt.BTN_FIND_PROJECT,
        callback_data="projects:find",
    )

    builder.button(
        text=txt.BTN_ALL_PROJECTS,
        callback_data="projects:all",
    )

    if user_role == UserRole.DEVELOPER:
        builder.button(
            text=txt.BTN_MY_PROJECTS,
            callback_data="profile_projects",
        )

    builder.button(
        text=txt.BTN_FAVORITES,
        callback_data=FavoritePage(),
    )

    builder.button(
        text=txt.BTN_RANDOM,
        callback_data="projects:random",
    )

    builder.button(
        text=txt.BTN_BACK_TO_CATALOG,
        callback_data="back_to_catalog",
    )

    if user_role == UserRole.DEVELOPER:
        builder.adjust(1, 2, 2, 1)
    else:
        builder.adjust(1, 1, 2, 1)

    return builder.as_markup()


def add_navigation(
    builder: InlineKeyboardBuilder,
    page: int,
    total_pages: int,
    previous: CallbackData,
    following: CallbackData,
    circular: bool = False,
) -> None:

    can_previous = page > 0 or (circular and total_pages > 1)
    can_next = page < total_pages - 1 or (circular and total_pages > 1)

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_PREVIOUS if can_previous else txt.BTN_DISABLED,
            callback_data=previous.pack() if can_previous else "noop",
        ),
        InlineKeyboardButton(
            text=txt.PAGE_COUNTER.format(current=page + 1, total=total_pages),
            callback_data="noop",
        ),
        InlineKeyboardButton(
            text=txt.BTN_NEXT if can_next else txt.BTN_DISABLED,
            callback_data=following.pack() if can_next else "noop",
        ),
    )


def get_project_categories_keyboard(
    items: list[dict], category: int = 0, page: int = 0,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    items = sorted(items, key=lambda item: (item["name"].casefold(), item["id"]))
    last = max(0, (len(items) - 1) // PAGE_SIZE)
    page = min(max(page, 0), last)
    start = page * PAGE_SIZE

    for item in items[start:start + PAGE_SIZE]:
        if category:
            action = ProjectPage(category=category, sub=item["id"])
        else:
            action = ProjectCategoryPage(category=item["id"])
        builder.button(text=item["name"], callback_data=action)

    if category:
        builder.button(text=txt.BTN_WHOLE_CATEGORY, callback_data=ProjectPage(category=category))

    builder.adjust(1)

    add_navigation(
        builder, page, last + 1,
        previous=ProjectCategoryPage(category=category, page=page - 1),
        following=ProjectCategoryPage(category=category, page=page + 1),
    )

    footer = InlineKeyboardBuilder()
    if category:
        footer.button(text=txt.BTN_CATEGORIES, callback_data=ProjectCategoryPage())
    footer.button(text=txt.BTN_PROJECTS_MENU, callback_data="catalog:projects")
    footer.adjust(1)
    builder.attach(footer)
    return builder.as_markup()


def get_project_view_keyboard(
    page: ProjectPage | FavoritePage,
    index: int,
    total: int,
    project_url: str,
    project_id: int,
    is_favorite: bool,
) -> InlineKeyboardMarkup:

    builder = InlineKeyboardBuilder()

    favorite_index = (
        index if isinstance(page, FavoritePage) else -1
    )

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_OPEN_PROJECT,
            url=project_url,
        ),
        get_favorite_button(
            project_id=project_id,
            is_favorite=is_favorite,
            favorite_index=favorite_index,
        ),
    )

    add_navigation(
        builder,
        index,
        total,
        previous=page.model_copy(
            update={"index": (index - 1) % total}
        ),
        following=page.model_copy(
            update={"index": (index + 1) % total}
        ),
        circular=True,
    )

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_PROJECTS_MENU,
            callback_data="catalog:projects",
        )
    )

    return builder.as_markup()


class CatalogProjectsPaginationCallback(CallbackData, prefix="cat_proj_page"):
    index: int  # Индекс проекта в списке (0, 1, 2...)


class RandomProject(CallbackData, prefix="random_project"):
    project_id: int


def get_random_project_keyboard(
    project_id: int,
    project_link: str,
    is_favorite: bool,
) -> InlineKeyboardMarkup:

    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_OPEN_PROJECT,
            url=project_link,
        ),
        get_favorite_button(
            project_id=project_id,
            is_favorite=is_favorite,
        ),
    )

    builder.row(
        InlineKeyboardButton(
            text=common.BTN_SPIN,
            callback_data=RandomProject(
                project_id=project_id,
            ).pack(),
        )
    )

    builder.row(
        InlineKeyboardButton(
            text=txt.BTN_PROJECTS_MENU,
            callback_data="catalog:projects",
        )
    )

    return builder.as_markup()
