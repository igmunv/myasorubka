from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.filters import StateFilter, Filter

from sqlalchemy.ext.asyncio import AsyncSession

import json, html

from states import RegistrationState

from shared.db.models.user import User, UserStatus, UserRole
from shared.utils.redis import get_redis_client

from shared.keyboards import get_main_keyboard_by_user_role, send_cancel_keyboard, get_go_keyboard, get_yes_no_keyboard, get_edit_profile_keyboard

from valids import normalize_text, validate_text, validate_project_url, normalize_portfolio_url


registration_router = Router()


class IsAllowedUser(Filter):
    async def __call__(self, message: Message, user: User) -> bool:
        return user.role == UserRole.DEVELOPER


registration_router.message.filter(IsAllowedUser())
registration_router.callback_query.filter(IsAllowedUser())


redis_client = get_redis_client()


MAX_NAME_SIZE = 32
MIN_NAME_SIZE = 3

MAX_ABOUT_SIZE = 250
MIN_ABOUT_SIZE = 50


@registration_router.message(RegistrationState(), F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext, user: User):

    user_data = await state.get_data()
    is_edit = user_data["is_edit"]
    
    await state.clear()

    if is_edit:

        await message.answer(
            "🙅‍♂️ <b>Редактирование профиля отменено</b>\n\n"
            "Все изменения отменены. Твой прежний профиль остался без изменений.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )

    else:

        await message.answer(
            "🙅‍♂️ <b>Регистрация отменена</b>\n\n"
            "Твой профиль не отправлен на модерацию. "
            "Когда будешь готов, сможешь начать регистрацию заново.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )


@registration_router.callback_query(StateFilter(None), F.data == "profile_registr")
async def process_butt_profile_registr(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    if user.status == UserStatus.READY:
        await callback.message.answer(
            "⚠️ <b>Регистрация уже пройдена!</b>\n\nЕсли хочешь изменить какую-то информацию о себе, то нажми на кнопку ниже",
            parse_mode="HTML",
            reply_markup=get_edit_profile_keyboard()
        )

    elif user.status == UserStatus.WAIT:
        await callback.message.answer(
            "⏳ <b>Твой профиль уже на модерации</b>\n\n"
            "Модераторы проверяют данные. "
            "Пока проверка не завершена, изменить профиль нельзя.\n\n"
            "Я сообщу тебе о результате!",
            parse_mode="HTML"
        )
        
    else:

        await state.set_state(RegistrationState.waiting_for_start)

        await state.update_data(is_edit=False)

        await send_cancel_keyboard(callback.message)

        await callback.message.answer(
            "🔥 <b>Давай создадим твой профиль!</b>\n\n"
            "Он понадобится для участия в Мясорубке. "
            "Если твой проект победит в батле, информация об авторе "
            "появится в отдельном посте на канале.\n\n"
            "Заполняй всё внимательно — эти данные увидит наше комьюнити!",
            parse_mode="HTML",
            reply_markup=get_go_keyboard()
        )

    await callback.answer()


@registration_router.callback_query(RegistrationState.waiting_for_start, F.data == "go")
async def process_go_reg_or_edit(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    if user.status == UserStatus.WAIT:
        await callback.message.answer(
            "⏳ <b>Твой профиль уже на модерации</b>\n\n"
            "Модераторы проверяют данные. "
            "Пока проверка не завершена, изменить профиль нельзя.\n\n"
            "Я сообщу тебе о результате!",
            parse_mode="HTML"
        )

    else:

        await state.set_state(RegistrationState.waiting_for_name)
        
        await callback.message.answer(
            "1️⃣ <b>Как тебя называть?</b>\n\n"
            "Укажи своё имя или никнейм.\n"
            f"<i>От {MIN_NAME_SIZE} до {MAX_NAME_SIZE} символов.</i>",
            parse_mode="HTML",
        )

    await callback.answer()


@registration_router.callback_query(StateFilter(None), F.data == "retry_registration")
async def process_retry_registration(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    
    if user.status == UserStatus.WAIT:
        await callback.message.answer(
            "🕘 <b>Твой профиль уже ожидает проверки!</b>\n\n"
            "Модераторы проверят его и я сообщу тебе о результате.\n\n"
            "🚀 Как только профиль одобрят, ты сможешь отправлять свои проекты на Мясорубку!",
            parse_mode="HTML"
        )

    elif user.status == UserStatus.READY:
        await callback.message.answer(
            "⚠️ <b>Регистрация уже пройдена!</b>\n\nЕсли хочешь изменить какую-то информацию о себе, то нажми на кнопку ниже",
            parse_mode="HTML",
            reply_markup=get_edit_profile_keyboard()
        )

    else:
    
        await state.set_state(RegistrationState.waiting_for_name)

        await state.update_data(is_edit=False)

        await send_cancel_keyboard(callback.message)

        await callback.message.answer(
            "1️⃣ <b>Как тебя называть?</b>\n\n"
            "Укажи своё имя или никнейм.\n"
            f"<i>От {MIN_NAME_SIZE} до {MAX_NAME_SIZE} символов.</i>",
            parse_mode="HTML",
        )

    await callback.answer()


@registration_router.message(RegistrationState.waiting_for_name)
async def process_name(message: Message, state: FSMContext):

    if not message.text:
        await message.answer(
            "❗️ <b>Не получилось принять имя</b>\n\n"
            f"Укажи имя или никнейм длиной от {MIN_NAME_SIZE} до "
            f"{MAX_NAME_SIZE} символов.\n"
            "Попробуй ещё раз:",
            parse_mode="HTML"
        )
        return

    clean_name = normalize_text(message.text, capitalize_leading_ru=False, ensure_trailing_dot=False)
    error_reason = validate_text(clean_name, min_len=MIN_NAME_SIZE, max_len=MAX_NAME_SIZE)

    if error_reason:
        await message.answer(
            f"❗️ <b>Не могу принять ответ:</b> {error_reason}\n\nПопробуй ещё раз:",
            parse_mode="HTML",
        )
        return

    await state.update_data(name=clean_name)
    await state.set_state(RegistrationState.waiting_for_portfolio)
    await message.answer(
        "2️⃣ <b>Где тебя можно найти?</b>\n\n"
        "Отправь ссылку на свой Telegram, GitHub, личный сайт "
        "или другой ресурс, где можно узнать о тебе побольше.",
        parse_mode="HTML",
    )


@registration_router.message(RegistrationState.waiting_for_portfolio)
async def process_portfolio(message: Message, state: FSMContext):
    if not message.text:
        await message.answer(
            "❗️ <b>Не получилось принять ссылку</b>\n\n"
            "Проверь, что отправил корректную ссылку на свой Telegram, "
            "GitHub, сайт или другой ресурс.\n"
            "Попробуй ещё раз:",
            parse_mode="HTML"
        )
        return

    normalized_url = normalize_portfolio_url(message.text)
    error_reason = validate_project_url(normalized_url)

    if error_reason:
        await message.answer(
            f"❗️ <b>Не могу принять ссылку:</b> {error_reason}\n\nПопробуй ещё раз:",
            parse_mode="HTML",
        )
        return

    await state.update_data(portfolio=normalized_url)
    await state.set_state(RegistrationState.waiting_for_about)
    await message.answer(
        "3️⃣ <b>Расскажи немного о себе</b>\n\n"
        "Чем занимаешься, какой у тебя опыт, какие технологии используешь? "
        "Можешь рассказать о своих интересах и увлечениях.\n\n"
        f"<i>От {MIN_ABOUT_SIZE} до {MAX_ABOUT_SIZE} символов.</i>",
        parse_mode="HTML",
    )


@registration_router.message(RegistrationState.waiting_for_about)
async def process_about(message: Message, state: FSMContext, db_session: AsyncSession, user: User):

    if not message.text:
        await message.answer(
            "❗️ <b>Не получилось получить описание</b>\n\n"
            "Расскажи немного о себе: чем занимаешься, какой у тебя опыт "
            "и какие технологии используешь.\n\n"
            f"<i>От {MIN_ABOUT_SIZE} до {MAX_ABOUT_SIZE} символов.</i>\n"
            "Попробуй ещё раз:",
            parse_mode="HTML",
        )
        return

    clean_about = normalize_text(message.text)
    error_reason = validate_text(clean_about, min_len=MIN_ABOUT_SIZE, max_len=MAX_ABOUT_SIZE)

    if error_reason:
        await message.answer(
            f"❗️ <b>Не могу принять ответ:</b> {error_reason}\n\nПопробуй ещё раз:",
            parse_mode="HTML",
        )
        return
    
    user_data = await state.get_data()
    name = user_data["name"]
    portfolio = user_data["portfolio"]

    await state.update_data(about=clean_about)
    await state.set_state(RegistrationState.waiting_for_check)

    await message.answer(

        f"👀 <b>Посмотри, как будет выглядеть информация о тебе "
        f"в посте, если твой проект победит:</b>\n\n"
        f'<blockquote>🏆 <b>Победитель МЯСОРУБКИ #123</b>\n\n'
        f"Здесь будет описание твоего проекта...\n\n"
        f"🥇 <b>Автор:</b> {html.escape(name)}\n"
        f"💬 <b>О себе:</b> {html.escape(clean_about)}\n"
        f'<b><a href="{html.escape(portfolio)}">🔗 Найти меня можно здесь</a></b>\n\n'
        f'⭐️ <b>Давайте поддержим автора и его проект!</b></blockquote>\n\n'
        f"Всё верно? Проверь данные перед отправкой на модерацию 👇",

        parse_mode="HTML", disable_web_page_preview=True, reply_markup=get_yes_no_keyboard())


@registration_router.callback_query(RegistrationState.waiting_for_check, F.data == "confirm_no")
async def process_no_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    await callback.answer()

    await callback.message.edit_text(
        "🔁 <b>Давай заполним профиль заново</b>\n\n"
        "Начнём с имени. После этого снова проверишь все данные "
        "перед отправкой на модерацию.",
        parse_mode="HTML"
    )
    
    await state.set_state(RegistrationState.waiting_for_name)
    
    await callback.message.answer(
        "1️⃣ <b>Как тебя называть?</b>\n\n"
        "Укажи своё имя или никнейм.\n"
        f"<i>От {MIN_NAME_SIZE} до {MAX_NAME_SIZE} символов.</i>",
        parse_mode="HTML",
    )

    
@registration_router.callback_query(RegistrationState.waiting_for_check, F.data == "confirm_yes")
async def process_yes_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    user_data = await state.get_data()
    name = user_data["name"]
    portfolio = user_data["portfolio"]
    about = user_data["about"]

    await callback.answer()

    if user:
        user.name = name
        user.portfolio = portfolio
        user.about = about
        user.status = UserStatus.WAIT

    else:
        user = User(
            id=callback.from_user.id,
            name=name,
            portfolio=portfolio,
            about=about,
            status=UserStatus.WAIT
        )
        db_session.add(user)

    await db_session.commit()

    payload = json.dumps({
        "_type": "registration",
        "user_id": callback.from_user.id,
        "name": user_data["name"],
        "portfolio": user_data["portfolio"],
        "about": about
    })
    await redis_client.lpush("public_admin_moder_queue", payload)

    await state.clear()

    await callback.message.answer(
        "⏳ <b>Профиль отправлен на модерацию!</b>\n\n"
        "Модераторы проверят заполненную информацию. "
        "Пока профиль находится на проверке, изменить его не получится.\n\n"
        "✅ После одобрения ты сможешь отправлять свои проекты "
        "на Мясорубку!\n\n"
        "📩 О результате проверки я сообщу.",
        parse_mode="HTML",
        reply_markup=get_main_keyboard_by_user_role(user)
    )