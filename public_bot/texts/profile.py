from shared.db.models.user import User, UserStatus
from shared.db.models.moderation import RegistrationModeration
from sqlalchemy.ext.asyncio import AsyncSession

import html


async def get_profile_main_text(user: User, db_session: AsyncSession) -> str:

    if user.status == UserStatus.NEW:
        return (
            "👤 <b>Давай знакомиться!</b>\n\n"
            "Чтобы размещать свои проекты на Мясорубке и пользоваться "
            "инструментами продвижения, тебе понадобится профиль разработчика.\n\n"
            "Расскажи немного о себе, чтобы пользователи знали, "
            "кто стоит за твоими разработками.\n\n"
            "⏳ Регистрация займёт всего пару минут."
        )

    elif user.status == UserStatus.FAIL:
        record = await db_session.get(RegistrationModeration, user.id)
        return (
            f"❌ <b>Профиль не прошёл модерацию</b>\n\n"
            f"Модератор отклонил твою заявку по следующей причине:\n\n"
            f"<blockquote>{html.escape(record.reason)}</blockquote>\n\n"
            f"👤 <b>Твой профиль</b>\n\n"
            f"<blockquote>👤 <b>Имя:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f"🔗 <b>Ссылка:</b> {html.escape(user.portfolio)}</blockquote>\n\n"
            f"✏️ Исправь данные и отправь профиль на повторную модерацию."
        )

    elif user.status == UserStatus.WAIT:
        return (
            f"👤 <b>Твой профиль</b>\n\n"
            f"<blockquote>"
            f"👤 <b>Имя:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f"🔗 <b>Ссылка:</b> {html.escape(user.portfolio)}"
            f"</blockquote>\n\n"
            f"🕘 <b>Статус:</b> <i>На модерации</i>\n\n"
            f"После одобрения профиля ты сможешь размещать свои проекты "
            f"на Мясорубке.\n\n"
            f"💡 Пока идёт проверка, редактировать профиль нельзя. "
            f"Я сообщу тебе о результате!"
        )

    elif user.status == UserStatus.READY:
        return (
            f"👤 <b>Твой профиль</b>\n\n"
            f"<blockquote>"
            f"👤 <b>Имя:</b> {html.escape(user.name)}\n"
            f"💬 <b>О себе:</b> {html.escape(user.about)}\n"
            f"🔗 <b>Ссылка:</b> {html.escape(user.portfolio)}"
            f"</blockquote>\n\n"
            f"✅ <b>Статус:</b> <i>Проверен</i>\n\n"
            f"🚀 Ты можешь размещать свои проекты на Мясорубке "
            f"и продвигать их!"
        )


PROJECT_HEADER = (
    "📂 <b>Проект {current} из {total}</b>\n\n"
)

PROJECT_CARD = (
    '🔢 <b><a href="{link}">{name} — {subtitle}</a></b>\n'
    "<b>👉 Суть:</b> {summ}\n"
    "<b>🔥 Почему круто:</b> {uniq}\n\n"
    "<b>📁 Категория:</b> {category_name}\n"
    "<b>🏷️ Подкатегория:</b> {sub_category_name}\n\n"
    "<b>👁 Просмотров:</b> {views_count}\n"
    "<b>❤️ В избранном:</b> {favorites_count}\n\n"
    "<b>Статус:</b> <i>{status}</i>\n"
)

STATUS_WAIT = "на модерации 🕘"
STATUS_FAIL = "модерация не пройдена ❌"
STATUS_READY = "одобрен ✅"
STATUS_ON_BATTLE = "участвует в батле 🥊"
STATUS_POST_BATTLE = "участвовал в батле 🏁"

UNKNOWN_CATEGORY = "Не указана"

REJECTION_REASON = (
    "<b>Причина отклонения:</b>\n"
    "<blockquote>{reason_text}</blockquote>"
)

NO_REASON = "Причина не указана"

REGISTER_FIRST = "⚠️ <b>Сначала создай профиль разработчика!</b>"

NO_PROJECTS = (
    "📂 <b>У тебя пока нет проектов</b>\n\n"
    "Самое время рассказать миру о своей разработке!\n\n"
    "🚀 Отправь свой первый проект на Мясорубку, "
    "а мы поможем тебе найти аудиторию."
)

NO_MORE_PROJECTS = "У тебя нет проектов"

PENDING = (
    "⏳ <b>Профиль ещё на модерации!</b>\n\n"
    "Пока идёт проверка, редактировать профиль нельзя. "
    "Я сообщу тебе о результате!"
)

EDIT_INTRO = (
    "✏️ <b>Давай обновим твой профиль!</b>\n\n"
    "Расскажи, чем ты занимаешься, какие технологии используешь "
    "и что тебе интересно разрабатывать.\n\n"
    "⚠️ <b>Отнесись к заполнению профиля ответственно!</b>\n"
    "Эта информация может использоваться в публикациях "
    "о твоих проектах. Профили с ошибками и некорректными "
    "данными могут не пройти модерацию."
)

STATUS_UPDATE_PENDING = "участвовал в батле 🏁 · правки на модерации 🕘"
