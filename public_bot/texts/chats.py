from html import escape


SELECT_CHATS_VIEW = (
    "💬 <b>Каталог IT-чатов</b>\n\n"
    "Находи единомышленников, обменивайся опытом, "
    "получай обратную связь и рассказывай о своих проектах "
    "в тематических сообществах.\n\n"
    "🔍 Ты можешь найти подходящий чат по заданным критериям "
    "или посмотреть все доступные чаты.\n\n"
    "🔄 Мы регулярно добавляем новые чаты и проверяем "
    "актуальность информации об уже существующих.\n\n"
    "👇 <b>Как будем искать?</b>"
)

FIND_CHAT_SELECT_CATEGORY = (
    "📁 <b>Выбери категорию</b>\n\n"
    "Чаты какой тематики тебя интересуют?"
)

FIND_CHAT_SELF_PROMO_ALLOWED = (
    "📢 <b>Планируешь рассказать о своём проекте в чате?</b>\n\n"
    "Если да, я покажу только те чаты, "
    "в которых разрешена самореклама."
)

FIND_CHAT_MEMBER_COUNT = (
    "👥 <b>Сколько участников должно быть в чате?</b>\n\n"
    "Выбери минимальное количество участников."
)

FIND_CHAT_ACTIVITY = (
    "⚡ <b>Какая активность в чате тебя интересует?</b>\n\n"
    "Выбери подходящий уровень активности."
)

CHATS_NOT_FOUND = (
    "😕 <b>Подходящих чатов не найдено</b>\n\n"
    "Попробуй изменить условия поиска "
    "или посмотреть все доступные чаты."
)

CHAT_CARD = (
    '<b><a href="{link}">{name}</a></b>\n\n'
    "👥 <b>Участников:</b> {members_count}\n"
    "{activity_emoji} <b>Активность:</b> {activity}\n"
    "🌐 <b>Язык:</b> {language}\n"
    "📢 <b>Самореклама:</b> {promo}\n\n"
    "📅 <i>Последняя проверка: {last_checked_at}</i>"
)


EMPTY_CATALOG = "😕 Пока что чатов нет."
RANDOM_CHAT_EMPTY = EMPTY_CATALOG

RANDOM_CHAT_NO_MORE = "Других чатов пока нет."

SEARCH_CANCELLED = "Поиск отменён."

INVALID_FILTERS = "⚠️ Некорректные параметры поиска."

CATEGORY_NOT_FOUND = "⚠️ Категория не найдена."

NO_MATCHES = "😕 Подходящих чатов не найдено."



BTN_FIND_CHAT = '🔍 Найти'
BTN_ALL_CHATS = '💬 Все'
BTN_OPEN_CHAT = '🔗 Перейти в чат'
BTN_CHATS_MENU = '💬 В меню чатов'
BTN_MEMBERS_100 = '100+'
BTN_MEMBERS_500 = '500+'
BTN_MEMBERS_1000 = '1 000+'
BTN_MEMBERS_5000 = '5 000+'
BTN_HIGH = '🔥 Высокая'
BTN_MEDIUM = '⚡ Средняя'
BTN_LOW = '💤 Низкая'
BTN_CANCEL_SEARCH = '↩️ Отменить поиск'

ACTIVITY = {
    "high": "высокая",
    "medium": "средняя",
    "low": "низкая"
}

ACTIVITY_EMOJIS = {
    "high": "🔥",
    "medium": "⚡",
    "low": "💤"
}


PROMO_ALLOWED = "разрешена"
PROMO_FORBIDDEN = "запрещена"


def chat_info(chat) -> str:
    level = chat.activity_level.value
    return CHAT_CARD.format(
        link=escape(chat.link),
        name=escape(chat.name),
        members_count=f"{chat.members_count:,}".replace(",", " "),
        activity_emoji=ACTIVITY_EMOJIS[level],
        activity=ACTIVITY[level],
        language=escape(chat.language),
        promo=PROMO_ALLOWED if chat.self_promo_allowed else PROMO_FORBIDDEN,
        last_checked_at=chat.last_checked_at.strftime("%d.%m.%y"),
    )