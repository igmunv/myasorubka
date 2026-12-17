import html
from shared.db.models.project import Project
from aiogram import html


def project_info(project: Project) -> str:
    return (
        f'<a href="{html.quote(project.link)}">'
        f'<b>{html.quote(project.name)} — {html.quote(project.subtitle)}</b>'
        f'</a>\n\n'

        f"👉 {html.bold('Суть:')} "
        f"{html.quote(project.summ)}\n"

        f"🔥 {html.bold('Почему круто:')} "
        f"{html.quote(project.uniq)}\n\n"

        f"{html.quote(project.category.name)} → \n"
        f"{html.quote(project.sub_category.name)}\n\n"
    )

PROJECTS_EMPTY = (
    "🦗 Проектов пока что нет..."
)

SELECT_PROJECTS_VIEW = "📦 Как показать проекты?"
FIND_PROJECT_SELECT_CATEGORY = "Выбери категорию проекта."
FIND_PROJECT_SELECT_SUBCATEGORY = "Выбери подкатегорию или нажми «🤷 Неважно», чтобы увидеть все проекты категории."
PROJECT_CATEGORIES_EMPTY = "Категорий пока нет."
PROJECTS_NOT_FOUND = "По этим условиям проектов пока нет."
BTN_FIND_PROJECT = "🔍 Найти проект"
BTN_ALL_PROJECTS = "📦 Все проекты"
BTN_RANDOM = "🎲 Великий рандом"
BTN_BACK_TO_CATALOG = "🗂️ Назад в каталог"
BTN_WHOLE_CATEGORY = "🤷 Неважно"
BTN_CATEGORIES = "⬅️ К категориям"
BTN_OPEN_PROJECT = "🔗 Открыть проект"
BTN_PROJECTS_MENU = "📦 Меню проектов"
BTN_PREVIOUS = "◀️"
BTN_NEXT = "▶️"
BTN_DISABLED = "⛔️"
PAGE_COUNTER = "{current}/{total}"

RANDOM_PROJECT_EMPTY = "😔 В каталоге пока нет проектов."

RANDOM_PROJECT_NO_MORE = "😅 Других проектов пока нет."