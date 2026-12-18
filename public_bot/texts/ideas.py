from html import escape

LABEL = "💡 Биржа идей"
INTRO = "💡 <b>Биржа идей</b>\n\nРасскажи, какого продукта тебе не хватает, или поддержи чужую идею."
NEW = "✍️ Предложить идею"
TAKEN = "🛠 Взялся за разработку"
ALL = "💡 Все"
MINE = "🫵 Мои"
TAKE = "🛠 Взяться за разработку"
TITLE = "Как назовём идею? Введи от 3 до 100 символов в одну строку."
BODY = "Опиши идею в одном сообщении (10–2000 символов). Имя автора не показываем."
COMMENT = "💬 Дополнения"
SOLUTION = "🔗 Решения"
ADD = "✍️ Дополнить идею"
OFFER = "🔗 Предложить решение"
NOTE = "Напиши дополнение (3–1000 символов)."
ASK_NAME = "1️⃣ Как называется проект? Введи название в одну строку, до 100 символов."
INVALID_NAME = "Введи название в одну строку, от 1 до 100 символов."
ASK_URL = "2️⃣ Пришли ссылку на проект. Можно без https://, например example.com."
LINK_INVALID = "Пришли одну ссылку без пояснения, например example.com или https://example.com."
ASK_DESCRIPTION = "3️⃣ Опиши, как проект решает задачу. Введи от 1 до {} символов."
LINK_CONFIRM = "Проверь решение перед отправкой на модерацию."
SEND = "Отправить на модерацию"
SENT = "Заявка сохранена и ждёт проверки модератором."
EMPTY = "Здесь пока пусто."
OWN = "За свою идею голосовать нельзя."
REGISTER = "Сначала зарегистрируй профиль разработчика."
WAIT = "Профиль ещё на проверке."
DONE = "Идея уже в твоём списке разработок."
CLOSE = "Закрыть идею"
CONFIRM = "Закрыть идею и убрать её из общей ленты?"
YES = "Да, закрыть"
NO = "Нет"
STALE = "Открой биржу заново через каталог."
STATUS = {"wait": "На проверке", "open": "Опубликована", "closed": "Закрыта", "fail": "Отклонена"}


def preview(title, body):
    return f"<b>{escape(title)}</b>\n\n{escape(body)}"


def card(row):
    return (preview(row.title, row.body) +
            f"\n\n📅 {row.created:%d.%m.%Y}   👍 {row.likes}   👎 {row.dislikes}"
            f"\n💬 Дополнений — {row.notes}\n🔗 Предложено решений — {row.links}"
            f"\n🛠 Взялись за разработку — {row.taken}")
BACK = "↩️ К идее"
WHY = "Идея реализована?"
REAL = "Да, выбрать проект"
NO_PROJECT = "Пока нет одобренных проектов."
CHOOSE = "Выбери проект, который реализовал идею."
CLOSED = "Идея закрыта."
TAKEN_NOTICE = "🛠 За твою идею «{}» взялся разработчик."
PUBLISHED = "🎉 По твоей идее «{}» одобрен проект «{}». Посмотри, подходит ли он."
VIEW = "Посмотреть проект"
ASK = "Этот проект реализует идею с биржи?"
PICK = "Выбери идею, за которую ты взялся."
APPROVED = "✅ Одобрено"
REJECTED = "❌ Отклонено"
UPDATED = "К идее «{}» добавлено новое дополнение."
KINDS = {"idea": "Идея", "note": "Дополнение", "link": "Решение"}
CATALOG = "📦 Выбрать из каталога"
EXTERNAL = "🔗 Стороннее решение"
SOURCE = "Где нашлось решение?"
SELECT = "Предложить этот проект"
NO_CLOSE = "Нет, закрыть без проекта"

SAVED_IDEA = "Сохранил, жди модерации."
SHORT = "Слишком коротко. Минимум символов — {}. Сейчас — {}."
LONG = "Слишком длинно. Максимум символов — {}. Сейчас — {}."
ONE_LINE = "Напиши название в одну строку."


def idea_preview(title, body):
    return f"Вот так будет выглядеть твоя идея, норм?\n\n<blockquote>{preview(title, body)}</blockquote>"


def declined(number, title, reason):
    label = f"Идея №{number} — " if number else ""
    return (f"❌ <b>Ваша идея отклонена</b>\n\n{label}{escape(title)}"
            f"\n\n<blockquote>{escape(reason)}</blockquote>")

EDIT_IDEA = "Изменить"
SEND_IDEA = "Отправить"

BACK_TO_EXCHANGE = "💡 В биржу идей"
TAKE_SUCCESS = "🛠 Ты взялся за разработку этой идеи!"

LEAVE = "Отказаться от разработки"
LEAVE_PROMPT = (
    "Отказаться от разработки идеи «{}»?\n\n"
    "Она исчезнет из твоего списка разработок. Уже привязанный проект сохранит связь с идеей."
)
LEAVE_CONFIRM = "Да, отказаться"
KEEP_WORKING = "Продолжить разработку"
LEFT = "Ты отказался от разработки."

PROJECT_UNAVAILABLE = "Этот проект больше недоступен для этой идеи."

REALIZED = "✅ Реализованные"
SOLVED = "✅ Идея закрыта и добавлена в «Реализованные идеи»."
CLOSE_OPTIONS = "Как хочешь закрыть идею «{}»?"
PROJECT_OPTIONS = (
    "Хочешь закрыть идею «{}» и выбрать проект «{}» её решением? "
    "Можно выбрать другой проект или ссылку либо просто закрыть идею."
)
USE_PROJECT = "✅ Выбрать этот проект и закрыть"
USE_LINK = "✅ Выбрать эту ссылку и закрыть"
OTHER_SOLUTION = "Выбрать другой проект или ссылку"
FIND_SOLUTION = "Выбрать проект или ссылку"
WITHOUT_SOLUTION = "Закрыть без решения"
NO_SOLUTIONS = "Пока нет других одобренных проектов или ссылок."
REALIZED_IDEA = (
    "💡 <b>Идея</b>\n\n"
    "<blockquote>{idea}</blockquote>\n\n"
    "✅ <b>Реализация</b>\n\n"
    "<blockquote>{solution}</blockquote>"
)
RETURN_PROJECT = "↩️ К проекту"
RETURN_OPTIONS = "↩️ К выбору действия"


def solution_card(name: str, url: str, description: str) -> str:
    """Ссылка находится в названии проекта."""
    title = f'<a href="{escape(url)}"><b>{escape(name)}</b></a>'
    return f"{title}\n\n{escape(description)}" if description else title


NOTE_CONFIRM = "Проверь дополнение перед отправкой на модерацию."


def note_quote(body: str) -> str:
    """Пользовательский текст экранируем до добавления HTML-разметки."""
    return f"<blockquote>{escape(body)}</blockquote>"


def solution_quote(card_html: str) -> str:
    """Сохраняем ссылку в заголовке уже отформатированной карточки."""
    return f"<blockquote>{card_html}</blockquote>"

NOTE_APPROVED = (
    "✅ <b>Ваше дополнение к идее №{idea_id} одобрено!</b>\n\n"
    "{note}"
)