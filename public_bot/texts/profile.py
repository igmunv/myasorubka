from shared.db.models.user import User, UserStatus
from shared.db.models.moderation import RegistrationModeration
from sqlalchemy.ext.asyncio import AsyncSession

import html


async def get_profile_main_text(user: User, db_session: AsyncSession) -> str:

    if user.status == UserStatus.NEW:
        return (
            "👤 <b>У тебя пока нет профиля на Мясорубке</b>\n\n"
            "Создай профиль, чтобы отправлять свои проекты на батлы "
            "и получать возможность продвигать их вместе с нашим комьюнити!\n\n"
            "Регистрация займёт всего пару минут."
        )

    elif user.status == UserStatus.FAIL:
        record = await db_session.get(RegistrationModeration, user.id)
        return (
            f"👤 <b>Твой профиль (<i>модерация не пройдена ❌</i>):</b>\n\n"
            f"Для участия в батлах, необходимо <b>обязательно пройти регистрацию</b>. "
            f"Посмотри причину неудачной проверки, и попробуй решить её:\n\n"
            f"<blockquote>{record.reason}</blockquote>\n\n"
            f"Данные, которые ты вводил:\n\n"
            f"👤 <b>Имя:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f'🔗 <b>Ссылка:</b> {html.escape(user.portfolio)}\n\n'
            f"✏️ Исправь данные и отправь профиль на повторную модерацию."
        )

    elif user.status == UserStatus.WAIT:
        return (
            f"👤 <b>Твой профиль (<i>на модерации 🕘</i>):</b>\n\n"
            f"Так будет выглядеть твоя карточка в канале, если ты выиграешь батл 👇\n\n"
            f"<blockquote>🏛 <b>Зал славы: Название твоего проекта</b>\n\n"
            f"Здесь будет описание твоего проекта и причина его крутости...\n\n"
            f"🥇 <b>Победитель:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f'<b><a href="{html.escape(user.portfolio)}">🔗 Найти меня можно здесь</a></b>\n\n'
            f'⭐️ <b>Давайте поддержим автора и его проект!</b></blockquote>\n\n'
            f"💡 Пока профиль не прошел модерацию, его нельзя редактировать. Я сообщу решение модерации."
        )

    elif user.status == UserStatus.READY:
        return (
            f"👤 <b>Твой профиль (<i>проверено ✅</i>):</b>\n\n"
            f"Так будет выглядеть твоя карточка в канале, если ты выиграешь батл 👇\n\n"
            f"<blockquote>🏆 <b>Победитель МЯСОРУБКИ #123</b>\n\n"
            f"Здесь будет описание твоего проекта...\n\n"
            f"🥇 <b>Автор:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f'<b><a href="{html.escape(user.portfolio)}">🔗 Найти меня можно здесь</a></b>\n\n'
            f'⭐️ <b>Давайте поддержим автора и его проект!</b></blockquote>\n\n'
            f"💡 Хочешь что-то поправить или посмотреть свои проекты? Жми кнопки ниже"
        )
PROJECT_HEADER = (
    '📂 <b>Проект {current} из {total}</b>\n\n'
)

PROJECT_CARD = (
    '🔢 <b><a href="{link}">{name} — {subtitle}</a></b>\n'
    '<b>👉 Суть: </b>{summ}\n'
    '<b>🔥 Почему круто: </b>{uniq}\n\n'
    '<b>📁 Категория: </b>{category_name}\n'
    '<b>🏷️ Подкатегория: </b>{sub_category_name}\n\n'
    '<b>Статус: </b><i>{status}</i>\n'
)

STATUS_WAIT = 'на модерации 🕘'
UNKNOWN_CATEGORY = 'Не указана'
REJECTION_REASON = (
    '<b>Причина:\n'
    '</b><blockquote>{reason_text}</blockquote>'
)

STATUS_FAIL = 'модерация не пройдена ❌'
NO_REASON = 'Причина не указана'
REGISTER_FIRST = '⚠️ <b>Сначала нужно зарегистрироваться!</b>'
STATUS_READY = 'проверено ✅'
NO_PROJECTS = (
    '📂 <b>У тебя пока нет добавленных проектов</b>\n\n'
    'Отправь проект на Мясорубку — и он появится здесь!'
)

NO_MORE_PROJECTS = 'У тебя больше нет проектов'
PENDING = (
    '⏳ <b>Профиль ещё на модерации!</b>\n\n'
    'Дождись решения модератора. Пока проверка не завершена, редактировать профиль нельзя.'
)

EDIT_INTRO = (
    '✏️ <b>Давай обновим твой профиль!</b>\n\n'
    'Если твой проект победит, именно эта информация появится в посте о победителе на канале.\n\n'
    '🔥 Сделай так, чтобы аудитории было интересно узнать тебя!'
)

STATUS_ON_BATTLE = 'на батле 🥩'
STATUS_POST_BATTLE = 'после батла 🏖'
