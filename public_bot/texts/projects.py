from texts import common
from shared.db.models.project import Project
from aiogram import html


from html import escape


def project_summary(project: Project) -> str:
    """Общая часть карточки для каталога и уведомлений биржи."""
    return (
        f'<a href="{escape(project.link)}">'
        f'<b>{html.quote(project.name)} — {html.quote(project.subtitle)}</b>'
        f'</a>\n\n'

        f"👉 {html.bold('Суть:')} "
        f"{html.quote(project.summ)}\n"

        f"🔥 {html.bold('Почему круто:')} "
        f"{html.quote(project.uniq)}"
    )


def project_info(project: Project) -> str:
    """В каталоге дополнительно показываем категорию и подкатегорию."""
    return (
        f"{project_summary(project)}\n\n"
        f"{html.quote(project.category.name)} → \n"
        f"{html.quote(project.sub_category.name)}\n\n"
    )

PROJECTS_EMPTY = (
    "😕 Проектов пока что нет..."
)

PROJECTS_MENU_USER = (
    "📦 <b>Каталог проектов</b>\n\n"
    "Здесь собраны приложения, сервисы, боты и другие "
    "разработки участников Мясорубки.\n\n"
    "🔍 Ищи проекты по категориям, просматривай весь каталог "
    "или доверься Великому рандому!\n\n"
    "🔄 Каталог регулярно пополняется новыми проектами."
)

PROJECTS_MENU_DEVELOPER = (
    "📦 <b>Каталог проектов</b>\n\n"
    "Здесь собраны проекты разработчиков Мясорубки. "
    "Знакомься с чужими разработками, вдохновляйся "
    "и управляй собственными проектами.\n\n"
    "🚀 <b>Хочешь попасть в каталог?</b>\n"
    "Нажми «Отправить проект» в главном меню. "
    "После одобрения твоя разработка появится здесь!\n\n"
    "💡 Мы принимаем как бесплатные, так и коммерческие "
    "проекты с открытым или закрытым исходным кодом."
)


FIND_PROJECT_SELECT_CATEGORY = "Выбери категорию проекта."
FIND_PROJECT_SELECT_SUBCATEGORY = f"Выбери подкатегорию или нажми «{common.BTN_ANY}», чтобы увидеть все проекты категории."
PROJECT_CATEGORIES_EMPTY = "😕 Категорий пока нет."
PROJECTS_NOT_FOUND = "😕 По этим условиям проектов пока нет."
BTN_FIND_PROJECT = "🔍 Найти"
BTN_ALL_PROJECTS = "📦 Все"
BTN_MY_PROJECTS = "🫵 Мои"
BTN_RANDOM = common.BTN_RANDOM
BTN_BACK_TO_CATALOG = common.BTN_BACK_TO_CATALOG
BTN_WHOLE_CATEGORY = common.BTN_ANY
BTN_CATEGORIES = "⬅️ К категориям"
BTN_OPEN_PROJECT = "🔗 Открыть проект"
BTN_PROJECTS_MENU = "📦 Меню проектов"
BTN_PREVIOUS = common.BTN_PREVIOUS
BTN_NEXT = common.BTN_NEXT
BTN_DISABLED = common.BTN_DISABLED
PAGE_COUNTER = common.PAGE_COUNTER

RANDOM_PROJECT_EMPTY = PROJECTS_EMPTY

RANDOM_PROJECT_NO_MORE = "😕 Других проектов пока нет..."


BTN_FAVORITES = "❤️ Избранное"

BTN_ADD_FAVORITE = "🤍"
BTN_REMOVE_FAVORITE = "❤️"

FAVORITE_ADDED = "❤️ Проект добавлен в избранное"
FAVORITE_REMOVED = "💔 Проект удалён из избранного"

FAVORITES_EMPTY = (
    "🤍 В избранном пока пусто.\n\n"
    "Нажми на сердечко в карточке проекта, "
    "чтобы сохранить его здесь."
)

PROJECT_UNAVAILABLE = "😕 Проект больше недоступен."