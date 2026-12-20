import texts.common as common
import texts.registration as txt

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


@registration_router.message(RegistrationState(), F.text == common.BTN_CANCEL)
async def cmd_cancel(message: Message, state: FSMContext, user: User):

    user_data = await state.get_data()
    is_edit = user_data["is_edit"]
    
    await state.clear()

    if is_edit:

        await message.answer(
            txt.CANCEL_EDIT,
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )

    else:

        await message.answer(
            txt.CANCEL_REGISTRATION,
            parse_mode="HTML",
            reply_markup=get_main_keyboard_by_user_role(user)
        )


@registration_router.callback_query(StateFilter(None), F.data == "profile_registr")
async def process_butt_profile_registr(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    if user.status == UserStatus.READY:
        await callback.message.answer(
            txt.ALREADY_REGISTERED,
            parse_mode="HTML",
            reply_markup=get_edit_profile_keyboard()
        )

    elif user.status == UserStatus.WAIT:
        await callback.message.answer(
            txt.PENDING,
            parse_mode="HTML"
        )
        
    else:

        await state.set_state(RegistrationState.waiting_for_start)

        await state.update_data(is_edit=False)

        await send_cancel_keyboard(callback.message)

        await callback.message.answer(
            txt.INTRO,
            parse_mode="HTML",
            reply_markup=get_go_keyboard()
        )

    await callback.answer()


@registration_router.callback_query(RegistrationState.waiting_for_start, F.data == "go")
async def process_go_reg_or_edit(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    if user.status == UserStatus.WAIT:
        await callback.message.answer(
            txt.PENDING,
            parse_mode="HTML"
        )

    else:

        await state.set_state(RegistrationState.waiting_for_name)
        
        await callback.message.answer(
            txt.ASK_NAME.format(min_name_size=MIN_NAME_SIZE, max_name_size=MAX_NAME_SIZE),
            parse_mode="HTML",
        )

    await callback.answer()


@registration_router.message(RegistrationState.waiting_for_start)
async def fallback_waiting_for_start(message: Message):
    await message.answer(
        txt.WAITING_FOR_START,
        parse_mode="HTML",
        reply_markup=get_go_keyboard()
    )


@registration_router.callback_query(StateFilter(None), F.data == "retry_registration")
async def process_retry_registration(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):
    
    if user.status == UserStatus.WAIT:
        await callback.message.answer(
            txt.WAITING,
            parse_mode="HTML"
        )

    elif user.status == UserStatus.READY:
        await callback.message.answer(
            txt.ALREADY_REGISTERED,
            parse_mode="HTML",
            reply_markup=get_edit_profile_keyboard()
        )

    else:
    
        await state.set_state(RegistrationState.waiting_for_name)

        await state.update_data(is_edit=False)

        await send_cancel_keyboard(callback.message)

        await callback.message.answer(
            txt.ASK_NAME.format(min_name_size=MIN_NAME_SIZE, max_name_size=MAX_NAME_SIZE),
            parse_mode="HTML",
        )

    await callback.answer()


@registration_router.message(RegistrationState.waiting_for_name)
async def process_name(message: Message, state: FSMContext):

    if not message.text:
        await message.answer(
            txt.MISSING_NAME.format(min_name_size=MIN_NAME_SIZE, max_name_size=MAX_NAME_SIZE),
            parse_mode="HTML"
        )
        return

    clean_name = normalize_text(message.text, capitalize_leading_ru=False, ensure_trailing_dot=False)
    error_reason = validate_text(clean_name, min_len=MIN_NAME_SIZE, max_len=MAX_NAME_SIZE)

    if error_reason:
        await message.answer(
            txt.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML",
        )
        return

    await state.update_data(name=clean_name)
    await state.set_state(RegistrationState.waiting_for_portfolio)
    await message.answer(
        txt.ASK_LINK,
        parse_mode="HTML",
    )


@registration_router.message(RegistrationState.waiting_for_portfolio)
async def process_portfolio(message: Message, state: FSMContext):
    if not message.text:
        await message.answer(
            txt.MISSING_LINK,
            parse_mode="HTML"
        )
        return

    normalized_url = normalize_portfolio_url(message.text)
    error_reason = validate_project_url(normalized_url)

    if error_reason:
        await message.answer(
            txt.INVALID_LINK.format(error_reason=error_reason),
            parse_mode="HTML",
        )
        return

    await state.update_data(portfolio=normalized_url)
    await state.set_state(RegistrationState.waiting_for_about)
    await message.answer(
        txt.ASK_ABOUT.format(min_about_size=MIN_ABOUT_SIZE, max_about_size=MAX_ABOUT_SIZE),
        parse_mode="HTML",
    )


@registration_router.message(RegistrationState.waiting_for_about)
async def process_about(message: Message, state: FSMContext, db_session: AsyncSession, user: User):

    if not message.text:
        await message.answer(
            txt.MISSING_ABOUT.format(min_about_size=MIN_ABOUT_SIZE, max_about_size=MAX_ABOUT_SIZE),
            parse_mode="HTML",
        )
        return

    clean_about = normalize_text(message.text)
    error_reason = validate_text(clean_about, min_len=MIN_ABOUT_SIZE, max_len=MAX_ABOUT_SIZE)

    if error_reason:
        await message.answer(
            txt.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML",
        )
        return
    
    user_data = await state.get_data()
    name = user_data["name"]
    portfolio = user_data["portfolio"]

    await state.update_data(about=clean_about)
    await state.set_state(RegistrationState.waiting_for_check)

    await message.answer(

        txt.PREVIEW.format(
            name=html.escape(name),
            about=html.escape(clean_about),
            portfolio=html.escape(portfolio),
        ),

        parse_mode="HTML", disable_web_page_preview=True, reply_markup=get_yes_no_keyboard())


@registration_router.callback_query(RegistrationState.waiting_for_check, F.data == "confirm_no")
async def process_no_check_confirm(callback: types.CallbackQuery, state: FSMContext, db_session: AsyncSession, user: User):

    await callback.answer()

    await callback.message.edit_text(
        txt.RETRY,
        parse_mode="HTML"
    )
    
    await state.set_state(RegistrationState.waiting_for_name)
    
    await callback.message.answer(
        txt.ASK_NAME.format(min_name_size=MIN_NAME_SIZE, max_name_size=MAX_NAME_SIZE),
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
        txt.SUBMITTED,
        parse_mode="HTML",
        reply_markup=get_main_keyboard_by_user_role(user)
    )