from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import Row
from shared.db.models.user import User, UserRole
from texts import common as c, ideas as t


def btn(label, data):
    return InlineKeyboardButton(text=label, callback_data="ideas:" + data)


def kb(*rows):
    return InlineKeyboardMarkup(inline_keyboard=[row for row in rows if row])


def menu(user):
    return kb([btn(t.NEW, "new")],
              [btn(t.TAKEN, "work")] if user.role == UserRole.DEVELOPER else [],
              [btn(t.ALL, "all"), btn(t.MINE, "mine")],
              [btn(t.REALIZED, "done")],
              [InlineKeyboardButton(text=c.BTN_BACK_TO_CATALOG, callback_data="back_to_catalog")])


def navigation(previous: str, current: int, total: int, following: str) -> list[InlineKeyboardButton]:
    """Счётчик между стрелками не меняет текущую страницу."""
    return [
        btn(c.BTN_PREVIOUS, previous),
        btn(c.PAGE_COUNTER.format(current=current, total=total), "counter"),
        btn(c.BTN_NEXT, following),
    ]


def card(row: Row, scope: str, user: User) -> InlineKeyboardMarkup:
    """Автор видит статистику в тексте карточки, но не кнопки голосования."""
    key = f"{scope}:{row.id}"
    rows = []
    if row.status == "open":
        if row.author != user.id:
            like = "👍 ✅" if row.my_vote == 1 else "👍"
            dislike = "👎 ✅" if row.my_vote == -1 else "👎"
            rows.append([btn(like, f"up:{key}"), btn(dislike, f"down:{key}")])

        rows.append([btn(t.COMMENT, f"note:{key}:0"), btn(t.SOLUTION, f"link:{key}:0")])
        if user.role == UserRole.DEVELOPER:
            if row.is_taken_by_me:
                rows.append([btn(t.LEAVE, f"leave:{key}")])
            else:
                rows.append([btn(t.TAKE, f"take:{key}")])
        if scope == "mine":
            rows.append([btn(t.CLOSE, f"close:{key}")])
    rows.append(navigation(f"prev:{key}", row.position, row.total, f"next:{key}"))
    rows.append([btn(t.BACK_TO_EXCHANGE, "home")])
    return kb(*rows)


def choices(items, prefix, offset, back):
    rows = [[btn(item.title[:55], f"{prefix}:{item.id}")] for item in items[offset:offset+6]]
    nav = []
    if offset:
        nav.append(btn(c.BTN_PREVIOUS, f"{prefix}page:{offset-6}"))
    if offset+6 < len(items):
        nav.append(btn(c.BTN_NEXT, f"{prefix}page:{offset+6}"))
    return kb(*rows, nav, [back])


def preview_keyboard(token: str) -> InlineKeyboardMarkup:
    """Отмена для всех форм биржи доступна на Reply-клавиатуре."""
    return kb([btn(t.EDIT_IDEA, f"edit:{token}"), btn(t.SEND_IDEA, f"send:{token}")])
