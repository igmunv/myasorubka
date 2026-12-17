from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup
import math
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder, InlineKeyboardMarkup, InlineKeyboardButton
from shared.db.models.user import User, UserRole, UserStatus


def get_chats_view_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для выбора режима просмотра чатов"""
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🔍 Найти чат",
        callback_data="chats:find"
    )

    builder.button(
        text="💬 Все чаты",
        callback_data="chats:all"
    )

    builder.button(
        text="🗂️ Назад в каталог",
        callback_data="back_to_catalog"
    )

    builder.adjust(1)

    return builder.as_markup()


def get_settings_keyboard(user_role: UserRole, is_profile: bool = False) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру настроек на основе роли
    is_profile - откуда пришло событие. от этого зависит будет ли кнопка назад
    """
    builder = InlineKeyboardBuilder()

    role_change_text = "🛠 Стать разработчиком" if user_role == UserRole.USER else "🔍 Стать пользователем"
    
    builder.button(text=role_change_text, callback_data="settings:change_role")

    if is_profile:
        builder.button(text="👤 Назад в профиль", callback_data="back_to_profile")
        builder.adjust(1, 1)
    else:
        builder.adjust(1)
    
    return builder.as_markup()


def get_select_role_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для выбора роли"""
    builder = InlineKeyboardBuilder()
        
    builder.button(text="🔍 Пользователь", callback_data="role:user")
    builder.button(text="🛠 Разработчик", callback_data="role:developer")
    
    builder.adjust(2)
    
    return builder.as_markup()


def get_main_admin_keyboard() -> ReplyKeyboardMarkup:
    """Возвращает главную админскую клавиатуру"""
    builder = ReplyKeyboardBuilder()
    
    builder.button(text="🛂 Профили")
    builder.button(text="🛂 Проекты")
    builder.button(text="📢 Рассылка")
    # builder.button(text="↩️ Отозвать") # не реализовано
    
    builder.adjust(2, 2)
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Возвращает кнопку отмены"""
    builder = ReplyKeyboardBuilder()
    builder.button(text="❌ Отмена")
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def get_main_keyboard(user_role: UserRole) -> ReplyKeyboardMarkup:
    """Возвращает главную клавиатуру в зависимости от роли"""
    return get_main_developer_keyboard() if user_role == UserRole.DEVELOPER else get_main_user_keyboard()


def get_main_developer_keyboard() -> ReplyKeyboardMarkup:
    """Возвращает главную клавиатуру для разработчика"""
    builder = ReplyKeyboardBuilder()
    
    builder.button(text="🚀 Отправить проект")

    builder.button(text="🗂️ Каталог")
    builder.button(text="👤 Профиль")
    
    builder.adjust(1, 2)
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_main_user_keyboard() -> ReplyKeyboardMarkup:
    """Возвращает главную клавиатуру для пользователя"""
    builder = ReplyKeyboardBuilder()

    builder.button(text="🗂️ Каталог")
    builder.button(text="⚙️ Настройки")
    
    builder.adjust(2)
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_catalog_keyboard(user_role: UserRole) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру каталога"""
    builder = InlineKeyboardBuilder()
        
    builder.button(text="🏆 Зал славы", callback_data="catalog:hall_of_fame")
    builder.button(text="📦 Проекты", callback_data="catalog:projects")

    if user_role == UserRole.DEVELOPER:
        builder.button(text="💬 Чаты", callback_data="catalog:chats")
    
    # Располагаем их в один ряд (по 2 кнопки в строке)
    builder.adjust(1,1,1)
    
    return builder.as_markup()


def get_yes_no_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для ответа да или нет"""
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки с callback_data для отслеживания нажатий
    builder.button(text="✅ Да", callback_data="confirm_yes")
    builder.button(text="❌ Нет", callback_data="confirm_no")
    
    # Располагаем их в один ряд (по 2 кнопки в строке)
    builder.adjust(2)
    
    return builder.as_markup()


def get_go_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для непосредственного перехода к чему-то"""
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки с callback_data для отслеживания нажатий
    builder.button(text="Погнали!", callback_data="go")
    
    return builder.as_markup()


def get_retry_registration_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для повторной попытки регистрации"""
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки с callback_data для отслеживания нажатий
    builder.button(text="🔄 Попробовать еще раз", callback_data="retry_registration")
    
    return builder.as_markup()


def get_profile_keyboard(user: User) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для работы с профилем"""
    builder = InlineKeyboardBuilder()

    if user.status == UserStatus.NEW:
        builder.button(text="➕ Регистрация", callback_data="profile_registr")
        builder.button(text="⚙️ Настройки", callback_data="profile:settings")
        builder.adjust(2)

    elif user.status == UserStatus.FAIL:
        builder.button(text="🔄 Попробовать еще раз", callback_data="retry_registration")
        builder.button(text="⚙️ Настройки", callback_data="profile:settings")
        builder.adjust(1,1)

    elif user.status == UserStatus.WAIT:
        builder.button(text="⚙️ Настройки", callback_data="profile:settings")

    elif user.status == UserStatus.READY:
        builder.button(text="✏️ Изменить", callback_data="profile_edit")
        builder.button(text="📁 Мои Проекты", callback_data="profile_projects")
        builder.button(text="⚙️ Настройки", callback_data="profile:settings")
        builder.adjust(2, 1)
        
    return builder.as_markup()


def get_registration_button() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для регистрации"""
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Регистрация", callback_data="profile_registr")
    return builder.as_markup()


async def send_cancel_keyboard(message):
    """Отправляет клавиатуру отмены"""
    await message.answer(
        "В любой момент можно прерваться, нажав:\n<b>«❌ Отмена»</b>",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


def get_fix_project_button(project_id: int) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для исправления проекта"""
    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Исправить", callback_data=f"project_fix:{project_id}")
    return builder.as_markup()


def get_my_projects_button() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для просмотра проектов пользователя"""

    builder = InlineKeyboardBuilder()

    builder.button(text="📁 Мои Проекты", callback_data="profile_projects")
    
    return builder.as_markup()


def get_edit_profile_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру для редактирования профиля"""
    builder = InlineKeyboardBuilder()

    builder.button(text="✏️ Изменить", callback_data="profile_edit")

    return builder.as_markup()


# Класс для пагинации проектов

class CatalogProjectsPaginationCallback(CallbackData, prefix="cat_proj_page"):
    index: int  # Индекс проекта в списке (0, 1, 2...)


def get_catalog_projects_keyboard(
    current_index: int,
    total_count: int,
) -> InlineKeyboardMarkup:
    """Генерирует сетку клавиатуры для просмотра проектов в каталоге."""
    builder = InlineKeyboardBuilder()

    prev_index = current_index - 1 if current_index > 0 else total_count - 1
    next_index = current_index + 1 if current_index < total_count - 1 else 0

    builder.row(
        InlineKeyboardButton(
            text="◀️",
            callback_data=CatalogProjectsPaginationCallback(index=prev_index).pack(),
        ),
        InlineKeyboardButton(
            text=f"{current_index + 1} / {total_count}",
            callback_data="projects:current"
        ),
        InlineKeyboardButton(
            text="▶️",
            callback_data=CatalogProjectsPaginationCallback(index=next_index).pack(),
        ),
    )

    builder.row(
        InlineKeyboardButton(
            text="🗂️ Назад в каталог",
            callback_data="back_to_catalog",
        )
    )

    return builder.as_markup()


# Класс для пагинации проектов

class ProjectPaginationCallback(CallbackData, prefix="proj_page"):
    index: int  # Индекс проекта в списке (0, 1, 2...)


def get_project_keyboard(
    current_index: int,
    total_count: int,
    project_id: int,
) -> InlineKeyboardMarkup:
    """Генерирует сетку клавиатуры для просмотра проектов пользователя."""
    builder = InlineKeyboardBuilder()

    edit_button = InlineKeyboardButton(
        text="✏️ Изменить",
        callback_data=f"project_fix:{project_id}",
    )

    if total_count > 1:
        prev_index = current_index - 1 if current_index > 0 else total_count - 1
        next_index = current_index + 1 if current_index < total_count - 1 else 0

        builder.row(
            InlineKeyboardButton(
                text="◀️",
                callback_data=ProjectPaginationCallback(index=prev_index).pack(),
            ),
            edit_button,
            InlineKeyboardButton(
                text="▶️",
                callback_data=ProjectPaginationCallback(index=next_index).pack(),
            ),
        )
    else:
        builder.row(edit_button)

    builder.row(
        InlineKeyboardButton(
            text="👤 Назад в профиль",
            callback_data="back_to_profile",
        )
    )

    return builder.as_markup()


# Класс для пагинации проектов Зала славы

class HallOfFamePaginationCallback(CallbackData, prefix="hof_page"):
    index: int  # Индекс проекта в списке (0, 1, 2...)


def get_halloffame_keyboard(
    current_index: int,
    total_count: int
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if total_count > 1:
        prev_index = current_index - 1 if current_index > 0 else total_count - 1
        next_index = current_index + 1 if current_index < total_count - 1 else 0

        builder.row(
            InlineKeyboardButton(
                text="◀️",
                callback_data=HallOfFamePaginationCallback(index=prev_index).pack()
            ),
            InlineKeyboardButton(
                text=f"{current_index + 1} / {total_count}",
                callback_data="hall_of_fame:current"
            ),
            InlineKeyboardButton(
                text="▶️",
                callback_data=HallOfFamePaginationCallback(index=next_index).pack()
            )
        )

    builder.row(
        InlineKeyboardButton(
            text="🗂️ Назад в каталог",
            callback_data="back_to_catalog"
        )
    )

    return builder.as_markup()


# Классы для пагинации категорий и подкатегорий


class CategoryPagination(CallbackData, prefix="cat_page"):
    page: int

class SubCategoryPagination(CallbackData, prefix="subcat_page"):
    page: int

class CategorySelect(CallbackData, prefix="cat_select"):
    id: int

class SubCategorySelect(CallbackData, prefix="subcat_select"):
    id: int


def get_categories_keyboard(
    categories: list[dict], page: int = 0, items_per_page: int = 5, is_subcat=False
) -> InlineKeyboardMarkup:
    """Генератор сетки категорий с пагинацией.

    :param categories: список словарей вида [{'id': 1, 'name': 'Категория 1'},
    ...]
    :param page: текущая страница (начиная с 0)
    :param items_per_page: количество категорий на одной странице
    :param is_subcat: определяет подкатегория ли это либо категория
    """
    builder = InlineKeyboardBuilder()

    total_items = len(categories)
    total_pages = math.ceil(total_items / items_per_page) if total_items > 0 else 1

    # Защита от выходов за границы страниц
    page = max(0, min(page, total_pages - 1))

    # Срез категорий для текущей страницы
    start_offset = page * items_per_page
    end_offset = start_offset + items_per_page
    page_categories = categories[start_offset:end_offset]

    # Добавляем кнопки категорий (каждая с новой строки)
    for cat in page_categories:
        if not is_subcat:
            builder.button(
                text=cat["name"],
                callback_data=CategorySelect(id=cat["id"]).pack(),
            )
        else:
            builder.button(
                text=cat["name"],
                callback_data=SubCategorySelect(id=cat["id"]).pack(),
            )
    builder.adjust(1)  # по 1 кнопке в ряду для категорий

    builder.row(
        InlineKeyboardButton(
            text="❌ Нет подходящей", callback_data="no_category_chosen"
        )
    )

    # Формируем навигационную строку
    nav_buttons = []

    # Кнопка «Назад»
    if page > 0:
        if not is_subcat:
            nav_buttons.append(
                InlineKeyboardButton(
                    text="⬅️ Назад",
                    callback_data=CategoryPagination(page=page - 1).pack(),
                )
            )
        else:
            nav_buttons.append(
                InlineKeyboardButton(
                    text="⬅️ Назад",
                    callback_data=SubCategoryPagination(page=page - 1).pack(),
                )
            )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text="⛔️", callback_data="noop")
        )  # заглушка

    # Счетчик страниц
    nav_buttons.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total_pages}", callback_data="noop"
        )
    )

    # Кнопка «Вперед»
    if page < total_pages - 1:
        if not is_subcat:
            nav_buttons.append(
                InlineKeyboardButton(
                    text="Вперед ➡️",
                    callback_data=CategoryPagination(page=page + 1).pack(),
                )
            )
        else:
            nav_buttons.append(
                InlineKeyboardButton(
                    text="Вперед ➡️",
                    callback_data=SubCategoryPagination(page=page + 1).pack(),
                )
            )
    else:
        nav_buttons.append(
            InlineKeyboardButton(text="⛔️", callback_data="noop")
        )  # заглушка

    builder.row(*nav_buttons)

    return builder.as_markup()


def get_main_keyboard_by_user_role(user: User) -> ReplyKeyboardMarkup | None:
    """Возвращает главную клавиатуру пользователю в зависимости от его роли"""
    return get_main_user_keyboard() if user.role == UserRole.USER else get_main_developer_keyboard() if user.role == UserRole.DEVELOPER else None