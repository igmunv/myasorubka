import json
from contextlib import suppress
from html import escape
from uuid import uuid4

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import Row, text

from shared.db.models.ideas import IdeaPost
from shared.db.models.project import Project
from shared.db.models.user import User, UserRole, UserStatus
from shared.db.requests import ideas as repo
from shared.keyboards import get_registration_button, get_cancel_keyboard, get_main_keyboard_by_user_role
from shared.utils.redis import get_redis_client
from shared.db.requests.project import get_catalog_project
from states import IdeaState
from texts.projects import project_summary
from valids import normalize_text, normalize_url, validate_project_url, validate_text
from texts import ideas as t, common as c
from keyboards.ideas import btn, kb, menu, card, preview_keyboard, navigation

ideas_router = Router()
redis = get_redis_client()


def get_ideas_intro(user: User) -> str:
    if user.role == UserRole.DEVELOPER:
        return t.INTRO_DEVELOPER

    return t.INTRO_USER


async def edit(
    q: CallbackQuery,
    body: str,
    markup: InlineKeyboardMarkup,
    confirmation: str | None = None,
) -> None:
    """Обновляем карточку и при необходимости показываем подтверждение действия."""
    try:
        await q.message.edit_text(body, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
    except TelegramBadRequest as exc:
        if "message is not modified" not in exc.message:
            raise
    if confirmation:
        await q.answer(confirmation, show_alert=True)
    else:
        await q.answer()


async def begin(
    event: CallbackQuery | Message,
    state: FSMContext,
    kind: str,
    idea: int = 0,
    scope: str = "all",
    from_main: bool = False,
) -> None:
    """Начинает создание идеи, дополнения или стороннего решения."""

    # Определяем источник действия — Inline или Reply.
    if isinstance(event, CallbackQuery):
        await event.answer()
        message = event.message
    else:
        message = event

    # Сохраняем данные черновика и исходный раздел.
    await state.set_data({
        "kind": kind,
        "idea": idea,
        "scope": scope,
        "token": uuid4().hex,
        "from_main": from_main,
    })

    first_step = {
        "idea": IdeaState.title,
        "note": IdeaState.body,
        "link": IdeaState.solution_name,
    }

    prompts = {
        "idea": t.TITLE,
        "note": t.NOTE,
        "link": t.ASK_NAME,
    }

    await state.set_state(first_step[kind])

    await message.answer(
        prompts[kind],
        reply_markup=get_cancel_keyboard(),
    )


@ideas_router.message(StateFilter(None), F.text == t.NEW)
async def propose_idea(
    message: Message,
    state: FSMContext,
    user: User,
) -> None:
    """Начинает подачу идеи из главного меню пользователя."""

    if user.role != UserRole.USER:
        return

    await begin(message, state, "idea", from_main=True)


def format_solution(body: str) -> str:
    """Старые сообщения без отдельных полей показываем целиком."""
    fields = body.split("\n", 2)
    if len(fields) >= 2 and fields[1].startswith(("http://", "https://")):
        try:
            if not validate_project_url(fields[1], max_len=1000):
                name, link = fields[:2]
                description = fields[2] if len(fields) == 3 else ""
                return t.solution_card(name, link, description)
        except ValueError:
            pass
    return escape(body)


async def input_solution(message: Message, state: FSMContext, value: str) -> None:
    """Последовательно собираем поля и сохраняем их в прежнем формате модерации."""
    draft = await state.get_data()
    step = await state.get_state()
    cancel_keyboard = get_cancel_keyboard()

    if step == IdeaState.solution_name.state or "solution_name" not in draft:
        value = normalize_text(value, capitalize_leading_ru=False, ensure_trailing_dot=False)
        error_reason = validate_text(value, min_len=1, max_len=100)
        if error_reason:
            await message.answer(
                c.INVALID_ANSWER.format(error_reason=error_reason),
                parse_mode="HTML",
                reply_markup=cancel_keyboard,
            )
            return

        await state.update_data(solution_name=value)
        await state.set_state(IdeaState.solution_url)
        return await message.answer(t.ASK_URL, reply_markup=cancel_keyboard)

    if step == IdeaState.solution_url.state:
        url = normalize_url(value)
        try:
            error = validate_project_url(url, max_len=500)
        except ValueError:
            error = t.LINK_INVALID
        if error or any(char.isspace() for char in value):
            notice = t.LONG.format(500, len(url)) if len(url) > 500 else t.LINK_INVALID
            return await message.answer(notice, reply_markup=cancel_keyboard)
        await state.update_data(solution_url=url)
        await state.set_state(IdeaState.solution_description)
        remaining = 1000 - len(draft["solution_name"]) - len(url) - 2
        return await message.answer(t.ASK_DESCRIPTION.format(remaining), reply_markup=cancel_keyboard)

    name, url = draft["solution_name"], draft["solution_url"]
    limit = 1000 - len(name) - len(url) - 2
    # Проверяем итоговый размер с учётом точки, добавленной при нормализации.
    value = normalize_text(value)
    error_reason = validate_text(value, min_len=1, max_len=limit)
    if error_reason:
        await message.answer(
            c.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML",
            reply_markup=cancel_keyboard,
        )
        return

    await state.update_data(body=f"{name}\n{url}\n{value}")
    await state.set_state(IdeaState.preview)
    await message.answer(
        t.LINK_CONFIRM + "\n\n" + t.solution_quote(t.solution_card(name, url, value)),
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=preview_keyboard(draft["token"]),
    )


@ideas_router.callback_query(IdeaState.preview, F.data.startswith("ideas:edit:"))
async def edit_draft(callback: CallbackQuery, state: FSMContext) -> None:
    """Начинаем повторный ввод. Старые кнопки не должны отправить новый черновик."""
    draft = await state.get_data()
    if draft.get("kind") not in ("idea", "note", "link") or callback.data.split(":")[-1] != draft.get("token"):
        await callback.answer(t.STALE)
        return

    # При правке дополнения сохраняем идею и раздел для возврата по кнопке отмены.
    await begin(
        callback,
        state,
        draft["kind"],
        draft.get("idea", 0),
        draft.get("scope", "all"),
        from_main=draft.get("from_main", False),
    )
    with suppress(TelegramBadRequest):
        await callback.message.edit_reply_markup(reply_markup=None)


@ideas_router.message(StateFilter(IdeaState.title, IdeaState.body, IdeaState.solution_name,
                                       IdeaState.solution_url, IdeaState.solution_description), F.text,
                      ~F.text.startswith("/"), F.text != c.BTN_CANCEL)
async def input_text(message: Message, state: FSMContext) -> None:
    """Проверяем текст до сохранения, чтобы автор и модератор видели одну версию."""
    data = await state.get_data()
    kind = data["kind"]
    if kind == "link":
        return await input_solution(message, state, message.text.strip())

    is_title = await state.get_state() == IdeaState.title.state
    value = normalize_text(message.text)

    if is_title:
        minimum, maximum = 3, 100
    else:
        minimum, maximum = (10, 2000) if kind == "idea" else (3, 1000)

    error_reason = validate_text(
        value,
        min_len=minimum,
        max_len=maximum,
        forbid_special_chars=not (kind == "idea" and not is_title),
    )

    if error_reason:
        await message.answer(
            c.INVALID_ANSWER.format(error_reason=error_reason),
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        return

    if is_title:
        await state.update_data(title=value)
        await state.set_state(IdeaState.body)
        await message.answer(t.BODY, reply_markup=get_cancel_keyboard())
        return

    await state.update_data(body=value)
    await state.set_state(IdeaState.preview)
    if kind == "idea":
        preview = t.idea_preview(data["title"], value)
    else:
        preview = t.NOTE_CONFIRM + "\n\n" + t.note_quote(value)
    await message.answer(preview, parse_mode="HTML", disable_web_page_preview=True,
                         reply_markup=preview_keyboard(data["token"]))


async def restore_menu(message, user, notice):
    await message.answer(notice, reply_markup=get_main_keyboard_by_user_role(user))
    await message.answer(get_ideas_intro(user), parse_mode="HTML", reply_markup=menu(user))


@ideas_router.message(StateFilter(IdeaState), F.text == c.BTN_CANCEL)
async def cancel_input(
    message: Message, state: FSMContext, user: User, db_session: AsyncSession,
) -> None:
    """Возвращаем основную клавиатуру и заново загружаем карточку после отмены."""
    draft = await state.get_data()
    await state.clear()

    if draft.get("from_main"):
        await message.answer(
            c.CANCELLED,
            reply_markup=get_main_keyboard_by_user_role(user),
        )
        return

    if draft.get("kind") not in ("note", "link"):
        await restore_menu(message, user, c.CANCELLED)
        return

    scope = draft.get("scope", "all")
    idea = await repo.page(db_session, scope, user.id, draft["idea"], "same")
    if not idea:
        # Пока писали дополнение, автор мог закрыть идею.
        await restore_menu(message, user, t.STALE)
        return

    await message.answer(c.CANCELLED, reply_markup=get_main_keyboard_by_user_role(user))
    body = t.card(idea)
    if scope == "mine":
        body += "\n" + t.STATUS[idea.status]
    await message.answer(body, reply_markup=card(idea, scope, user), parse_mode="HTML",
                         disable_web_page_preview=True)


@ideas_router.callback_query(IdeaState.preview, F.data.startswith("ideas:send:"))
async def send(
    callback: CallbackQuery,
    state: FSMContext,
    db_session: AsyncSession,
    user: User,
) -> None:
    """Сохраняет заявку и отправляет её на модерацию."""

    data = await state.get_data()

    # Проверяем актуальность кнопки.
    if callback.data.split(":")[-1] != data["token"] or user.role == UserRole.NEW:
        await callback.answer(t.STALE)
        return

    # Сохраняем заявку в PostgreSQL.
    key = await repo.submit(db_session, user.id, data)

    # Отправляем заявку в очередь модерации.
    if key:
        await redis.lpush(
            "public_admin_moder_queue",
            json.dumps({
                "_type": "exchange",
                "kind": data["kind"],
                "id": key,
            }),
        )

    await state.clear()
    await callback.answer()

    # Удаляем сообщение с предпросмотром.
    with suppress(TelegramBadRequest):
        await callback.message.delete()

    # Если заявка не сохранилась.
    if not key:
        await restore_menu(callback.message, user, t.STALE)
        return

    # Выбираем текст уведомления в зависимости от типа заявки.
    notice = {
        "idea": t.SAVED_IDEA,
        "note": t.SAVED_NOTE,
        "link": t.SAVED_SOLUTION,
    }[data["kind"]]

    # После отправки дополнения возвращаемся к исходной идее.
    if data["kind"] == "note":
        scope = data.get("scope", "all")

        idea = await repo.page(
            db_session,
            scope,
            user.id,
            data["idea"],
            "same",
        )

        if idea:
            await callback.message.answer(
                notice,
                reply_markup=get_main_keyboard_by_user_role(user),
                parse_mode="HTML",
            )

            body = t.card(idea)

            if scope == "mine":
                body += "\n" + t.STATUS[idea.status]

            await callback.message.answer(
                body,
                reply_markup=card(idea, scope, user),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            return

    # После отправки идеи или решения возвращаемся в меню биржи.
    await restore_menu(callback.message, user, notice)


async def posts(
    callback: CallbackQuery, session: AsyncSession, idea: Row, scope: str, kind: str, offset: int,
) -> None:
    """Одна карточка на страницу, включая проекты разработчиков и внешние решения."""
    key = f"{scope}:{idea.id}"
    is_note = kind == "note"
    total = idea.notes if is_note else idea.links
    body = t.EMPTY
    controls = []

    if total:
        offset %= total
        if is_note:
            entry = await repo.first(session, """
                SELECT body FROM exchange_posts
                WHERE idea=:idea AND kind='note' AND status='open'
                ORDER BY created_at DESC, id DESC
                LIMIT 1 OFFSET :offset
            """, idea=idea.id, offset=offset)
            if entry:
                body = t.note_quote(entry.body)
        else:
            option = await repo.solution_page(session, idea.id, offset)
            if option is None:
                return await callback.answer(t.STALE)
            total = option.total
            if option.kind == "project":
                project = await repo.approved_implementation(session, idea.id, option.id)
                if project is None:
                    return await callback.answer(t.PROJECT_UNAVAILABLE)
                body = project_summary(project)
            else:
                body = format_solution(option.body)

        controls = navigation(
            f"{kind}:{key}:{(offset - 1) % total}", offset + 1, total,
            f"{kind}:{key}:{(offset + 1) % total}",
        )

    label = t.COMMENT if is_note else t.SOLUTION
    add = btn(t.ADD if is_note else t.OFFER, f"add{kind}:{key}")
    await edit(callback, f"<b>{label}</b>\n\n{body}",
               kb(controls, [add], [btn(t.BACK, f"same:{key}")]))


async def show_closing_options(
    callback: CallbackQuery, session: AsyncSession, idea: Row, project_id: int,
) -> None:
    """Из уведомления предлагаем текущий проект первым вариантом."""
    key = f"mine:{idea.id}"
    title = escape(idea.title)
    body = t.CLOSE_OPTIONS.format(title)
    back = btn(t.BACK, f"same:{key}")
    options = []

    if project_id:
        project = await repo.approved_implementation(session, idea.id, project_id)
        if not project:
            return await callback.answer(t.PROJECT_UNAVAILABLE, show_alert=True)
        body = t.PROJECT_OPTIONS.format(title, escape(project.name))
        options.append([btn(t.USE_PROJECT, f"finish:{key}:{project_id}")])
        back = btn(t.RETURN_PROJECT, f"project:{key}:{project_id}")

    label = t.OTHER_SOLUTION if project_id else t.FIND_SOLUTION
    await edit(callback, body, kb(
        *options, [btn(label, f"choose:{key}:{project_id}:0")],
        [btn(t.WITHOUT_SOLUTION, f"finish:{key}:0")], [back],
    ))


def solution_sources(key: str) -> list:
    return [
        [btn(t.CATALOG, f"catalog:{key}:0")],
        [btn(t.EXTERNAL, f"external:{key}")],
    ]


async def show_solution_option(
    callback: CallbackQuery, session: AsyncSession, idea: Row, excluded: int, offset: int,
) -> None:
    """Показываем решение целиком до того, как автор закроет идею."""
    option = await repo.solution_page(session, idea.id, offset, excluded)
    key = f"mine:{idea.id}"
    back = btn(t.RETURN_OPTIONS, f"close:{key}:{excluded}")
    if not option:
        return await edit(callback, t.SOURCE + "\n\n" + t.CLOSE_SOLUTION_HINT,
                          kb(*solution_sources(key), [back]))

    if option.kind == "project":
        project = await repo.approved_implementation(session, idea.id, option.id)
        if not project:
            return await callback.answer(t.PROJECT_UNAVAILABLE)
        body = project_summary(project)
        confirm = btn(t.USE_PROJECT, f"finish:{key}:{option.id}")
    else:
        body = format_solution(option.body)
        confirm = btn(t.USE_LINK, f"resolve:{key}:{option.id}")

    prefix = f"choose:{key}:{excluded}"
    controls = navigation(
        f"{prefix}:{(offset - 1) % option.total}", offset + 1, option.total,
        f"{prefix}:{(offset + 1) % option.total}",
    )
    await edit(callback, body, kb(
        [confirm], controls, *solution_sources(key), [back],
    ))


async def close(
    callback: CallbackQuery, session: AsyncSession, idea: Row, action: str,
    selected: int, offset: int = 0,
) -> None:
    """Закрытие доступно только автору открытой идеи."""
    if idea.author != callback.from_user.id:
        return await callback.answer(t.STALE)
    if action == "close":
        return await show_closing_options(callback, session, idea, selected)
    if action == "choose":
        return await show_solution_option(callback, session, idea, selected, offset)
    if action == "resolve" and not selected:
        return await callback.answer(t.STALE)

    saved = await repo.finish_idea(
        session, idea.id, callback.from_user.id,
        project_id=(selected or None) if action == "finish" else None,
        post_id=selected if action == "resolve" else None,
    )
    if not saved:
        return await callback.answer(t.STALE)
    view = [btn(t.REALIZED, f"same:done:{idea.id}")] if selected else []
    await edit(callback, t.SOLVED if selected else t.CLOSED, kb(view, [btn(t.BACK_TO_EXCHANGE, "home")]))


async def show_realized(
    callback: CallbackQuery, session: AsyncSession, idea: Row, user: User,
) -> None:
    """Публикуем только тот вариант, который выбрал автор."""
    if idea.selected:
        project = await session.get(Project, idea.selected)
        if not project:
            return await callback.answer(t.PROJECT_UNAVAILABLE)
        solution = project_summary(project)
    else:
        post = await session.get(IdeaPost, idea.selected_post)
        if not post:
            return await callback.answer(t.STALE)
        solution = format_solution(post.body)

    body = t.REALIZED_IDEA.format(
        idea=t.preview(idea.title, idea.body),
        solution=solution,
    )
    await edit(callback, body, card(idea, "done", user))


async def handle_leave(
    callback: CallbackQuery,
    db_session: AsyncSession,
    user: User,
    idea: Row,
    scope: str,
    confirmed: bool,
) -> None:
    """Запрашиваем подтверждение и обновляем карточку в исходном разделе."""
    if user.role != UserRole.DEVELOPER or not idea.is_taken_by_me:
        await callback.answer(t.STALE)
        return

    if not confirmed:
        key = f"{scope}:{idea.id}"
        keyboard = kb(
            [btn(t.LEAVE_CONFIRM, f"unassign:{key}")],
            [btn(t.KEEP_WORKING, f"same:{key}")],
        )
        await edit(callback, t.LEAVE_PROMPT.format(escape(idea.title)), keyboard)
        return

    if not await repo.active(db_session, idea.id):
        await callback.answer(t.STALE)
        return
    if not await repo.leave_development(db_session, idea.id, user.id):
        await callback.answer(t.STALE)
        return
    await db_session.commit()

    # Из личного списка карточка исчезла. Показываем следующую или меню биржи.
    if scope == "work":
        current = await repo.page(db_session, scope, user.id, idea.id, "next")
        if current is None:
            current = await repo.page(db_session, scope, user.id)
    else:
        current = await repo.page(db_session, scope, user.id, idea.id, "same")

    if current is None:
        await edit(callback, get_ideas_intro(user), menu(user), t.LEFT)
        return

    body = t.card(current)
    if scope == "mine":
        body += "\n" + t.STATUS[current.status]
    await edit(callback, body, card(current, scope, user), t.LEFT)


@ideas_router.callback_query(StateFilter(None), F.data.startswith("ideas:"))
async def browse(callback, state, db_session, user):
    q, db = callback, db_session
    _, action, *args = q.data.split(":")
    if user.role == UserRole.NEW:
        return await q.answer(t.STALE)
    if action == "counter":
        return await q.answer()
    if action == "home":
        return await edit(q, get_ideas_intro(user), menu(user))
    if action == "new":
        return await begin(q, state, "idea")
    scope = args[0] if args else action
    if scope not in ("all", "mine", "work", "done") or (scope == "work" and user.role != UserRole.DEVELOPER):
        return await q.answer(t.STALE)
    cursor = int(args[1]) if len(args) > 1 else 0
    extra = int(args[2]) if len(args) > 2 else 0
    direction = action if action in ("prev", "next") else ("same" if cursor else "next")
    row = await repo.page(db, scope, user.id, cursor, direction)
    if not row and action in ("prev", "next"):
        row = await repo.page(db, scope, user.id, 0, direction)
    if not row:
        return await q.answer(t.EMPTY)
    if scope == "done":
        return await show_realized(q, db, row, user)
    if action not in ("prev", "next", "same", "all", "mine", "work"):
        if row.status != "open":
            return await q.answer(t.STALE)
        # Просмотр предложенного решения из уведомления.
        if action == "solution" and scope == "mine":

            post = await db.get(IdeaPost, extra)

            if (
                not post
                or post.idea != row.id
                or post.kind != "link"
                or post.status != "open"
                or row.author != user.id
            ):
                return await q.answer(t.SOLUTION_UNAVAILABLE)

            body = t.SOLUTION_PREVIEW.format(
                title=escape(row.title),
                solution=format_solution(post.body),
            )

            return await edit(
                q,
                body,
                kb(
                    [
                        btn(
                            t.MARK_REALIZED,
                            f"resolve:mine:{row.id}:{post.id}"
                        )
                    ],
                    [
                        btn(
                            t.BACK,
                            f"same:mine:{row.id}"
                        )
                    ],
                )
            )
        if action == "project" and scope == "mine":
            # Выборка mine уже ограничена идеями автора уведомления.
            project = await repo.approved_implementation(db, row.id, extra)
            body = project_summary(project) if project else t.PROJECT_UNAVAILABLE
            close_row = [btn(t.CLOSE, f"close:mine:{row.id}:{extra}")] if project else []
            return await edit(q, body, kb(close_row, [btn(t.BACK, f"same:mine:{row.id}")]))

        if action in ("leave", "unassign"):
            return await handle_leave(q, db, user, row, scope, confirmed=action == "unassign")
        if action in ("note", "link"):
            return await posts(q, db, row, scope, action, extra)
        key = f"{scope}:{row.id}"
        if action == "addnote":
            return await begin(q, state, "note", row.id, scope)
        if action == "addlink":
            return await edit(q, t.SOURCE, kb(*solution_sources(key), [btn(t.BACK, f"same:{key}")]))
        if action == "external":
            return await begin(q, state, "link", row.id, scope)
        if action in ("catalog", "select"):
            project, index, total = await get_catalog_project(db, extra)
            if not project:
                return await q.answer(t.EMPTY)
            if action == "select":
                if project.id != int(args[3]):
                    return await q.answer(t.STALE)
                added = await repo.recommend_project(db, row.id, project.id, user.id)
                if added is None:
                    return await q.answer(t.STALE)
                if added and row.author != user.id:
                    await redis.lpush("admin_public_moder_queue", json.dumps(dict(
                        _type="exchange", event="catalog_solution", user_id=row.author,
                        title=row.title, idea=row.id, project_id=project.id, name=project.name,
                    )))
                actions = []
                if row.author == user.id:
                    actions.append([btn(t.USE_PROJECT, f"finish:mine:{row.id}:{project.id}")])
                return await edit(q, project_summary(project), kb(
                    *actions, [btn(t.SOLUTION, f"link:{key}:0")],
                    [btn(t.BACK, f"same:{key}")],
                ), t.PROJECT_ADDED if added else t.PROJECT_EXISTS)
            return await edit(q, project_summary(project), kb(
                [btn(t.SELECT, f"select:{key}:{index}:{project.id}")],
                navigation(f"catalog:{key}:{(index-1)%total}", index+1, total,
                           f"catalog:{key}:{(index+1)%total}"),
                [btn(t.BACK, f"same:{key}")]))
        if action in ("close", "choose", "finish", "resolve"):
            offset = int(args[3]) if len(args) > 3 else 0
            return await close(q, db, row, action, extra, offset)
        if not await repo.active(db, row.id):
            return await q.answer(t.STALE)
        if action in ("up", "down"):
            if row.author == user.id:
                return await q.answer(t.OWN)
            await repo.vote(db, row.id, user.id, 1 if action == "up" else -1)
        elif action == "take" and user.role == UserRole.DEVELOPER:
            if user.status == UserStatus.WAIT:
                return await q.answer(t.WAIT)
            if user.status != UserStatus.READY:
                await q.message.answer(t.REGISTER, reply_markup=get_registration_button())
                return await q.answer()
            result = await db.execute(text("""INSERT INTO exchange_work(idea,developer)
                VALUES(:i,:u) ON CONFLICT DO NOTHING"""), dict(i=row.id, u=user.id))
            if not result.rowcount:
                return await q.answer(t.DONE)
            await db.commit()
            await redis.lpush("admin_public_moder_queue", json.dumps(
                dict(_type="exchange", event="taken", user_id=row.author, title=row.title)))
        else:
            return await q.answer(t.STALE)
        await db.commit()
        row = await repo.page(db, scope, user.id, cursor, "same")
        if not row:
            return await q.answer(t.STALE)
    body = t.card(row)
    if scope == "mine":
        body += "\n" + t.STATUS[row.status]
    confirmation = t.TAKE_SUCCESS if action == "take" else None
    await edit(q, body, card(row, scope, user), confirmation)
