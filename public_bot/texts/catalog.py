import html
from shared.db.models.project import Project


MAIN_CATALOG_USER_TEXT = (
    "🗂️ <b>Каталог Мясорубки</b>\n\n"
    "Здесь собраны полезные ресурсы для пользователей:\n"
    "• <b>Зал славы</b> — проекты-победители прошлых батлов.\n"
    "• <b>Проекты</b> — полный список проектов, которые когда-либо кидали в Мясорубку. можно реально найти что-то полезное"
)

MAIN_CATALOG_DEVELOPER_TEXT = (
    "🗂️ <b>Каталог Мясорубки</b>\n\n"
    "Здесь собраны полезные ресурсы для разработчиков:\n"
    "• <b>Зал славы</b> — проекты-победители прошлых батлов.\n"
    "• <b>Проекты</b> — полный список проектов, которые когда-либо кидали в Мясорубку.\n"
    "• <b>Чаты</b> — сообщества для продвижения проектов и нетворкинга."
)


HALL_OF_FAME_EMPTY = (
    "🦗 Зал славы пуст..."
)


PROJECTS_EMPTY = (
    "🦗 Проектов пока что нет..."
)


def hall_of_fame_project(project: Project):
    return (
        f'🏛 <b>Зал славы</b>\n\n'
        f'<b><a href="{html.escape(project.link)}">{html.escape(project.name)}</a></b> — {html.escape(project.subtitle)}\n\n'
        f'🥇 <b>Автор:</b> {html.escape(project.user.name)}\n'
        f'💬 <b>О себе:</b> {html.escape(project.user.about)}\n'
        f'<b><a href="{html.escape(project.user.portfolio)}">🔗 Найти автора можно здесь</a></b>\n'
    )


def project_info(project: Project):
    return (
        f"Проект: {project.name}"
    )