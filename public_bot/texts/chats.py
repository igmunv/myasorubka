from html import escape
SELECT_CHATS_VIEW = (
    "выбери как хочешь смотреть чаты: найти чаты по категории или посмотреть все чаты"
)

FIND_CHAT_SELECT_CATEGORY = (
    "выбери категорию"
)

FIND_CHAT_SELF_PROMO_ALLOWED = (
    "📢 Планируешь рассказать о своём проекте в чате?\n\n"
    "Если да, покажу только те чаты, где разрешён самопиар."
)

FIND_CHAT_MEMBER_COUNT = (
    "какое количество подписчиков в чате должно быть?"
)

FIND_CHAT_ACTIVITY = (
    "какая активность должна быть в чате"
)

CHATS_NOT_FOUND = (
    "😕 <b>Чатов не найдено</b>\n\n"
    "По заданным критериям не удалось найти подходящие чаты.\n\n"
    "Попробуй изменить условия поиска или посмотреть все чаты."
)

CHAT_CARD = (
    '<b><a href="{link}">{name}</a></b>\n\n'
    "👥 <b>Участников:</b> {members_count}\n"
    "{activity_emoji} <b>Активность:</b> {activity}\n"
    "🌐 <b>Язык:</b> {language}\n"
    "📢 <b>Самореклама:</b> {promo}"
)

RANDOM_CHAT_EMPTY = "😔 В каталоге пока нет чатов."

RANDOM_CHAT_NO_MORE = "😅 Других чатов пока нет."
SEARCH_CANCELLED = 'Поиск отменён'
INVALID_FILTERS = 'Некорректные параметры поиска'
CATEGORY_NOT_FOUND = 'Категория не найдена'
NO_MATCHES = '😕 Чатов с такими критериями не найдено.'
EMPTY_CATALOG = '😕 В каталоге пока нет чатов.'
BTN_FIND_CHAT = '🔍 Найти чат'
BTN_ALL_CHATS = '💬 Все чаты'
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
    )
