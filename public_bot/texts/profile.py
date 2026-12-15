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