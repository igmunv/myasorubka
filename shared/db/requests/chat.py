from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from shared.db.models.chat import Chat, ChatCategory, ActivityLevels


async def create_chat(
    db_session: AsyncSession,
    name: str,
    link: str,
    category_ids: list[int],
    members_count: int,
    language: str = "русский",
    self_promo_allowed: bool = True,
    activity_level: ActivityLevels = ActivityLevels.MEDIUM,
) -> Chat | None:

    # Получаем категории из БД
    result = await db_session.execute(
        select(ChatCategory).where(
            ChatCategory.id.in_(category_ids)
        )
    )
    categories = result.scalars().all()

    # Проверяем, что все переданные категории существуют
    if len(categories) != len(set(category_ids)):
        return None

    chat = Chat(
        name=name,
        link=link,
        language=language,
        self_promo_allowed=self_promo_allowed,
        members_count=members_count,
        activity_level=activity_level,
        categories=list(categories),
    )

    db_session.add(chat)

    try:
        await db_session.commit()
        await db_session.refresh(chat)
    except Exception:
        await db_session.rollback()
        raise

    return chat


async def get_chats(
    session: AsyncSession,
    offset: int = 0,
    limit: int = 1
) -> list[Chat]:

    stmt = (
        select(Chat)
        .order_by(Chat.created_at.asc(), Chat.id.asc())
        .offset(offset)
        .limit(limit)
    )

    result = await session.scalars(stmt)

    return list(result.all())


async def get_all_chat_categories(session: AsyncSession) -> list[ChatCategory]:
    stmt = select(ChatCategory).order_by(ChatCategory.id)
    result = await session.execute(stmt)
    return list(result.scalars().all())


from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.chat import Chat, ActivityLevels


from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from shared.db.models.chat import Chat, ActivityLevels


async def find_chats(
    session: AsyncSession,
    category_id: int | None = None,
    self_promo_allowed: bool | None = None,
    min_members: int | None = None,
    activity: str | None = None,
    offset: int = 0,
    limit: int | None = None,
) -> list[Chat]:

    query = (
        select(Chat)
        .options(selectinload(Chat.categories))
    )

    if category_id is not None:
        query = query.where(
            Chat.categories.any(id=category_id)
        )

    if self_promo_allowed is not None:
        query = query.where(
            Chat.self_promo_allowed == self_promo_allowed
        )

    if min_members is not None:
        query = query.where(
            Chat.members_count >= min_members
        )

    if activity is not None:
        query = query.where(
            Chat.activity_level == ActivityLevels(activity)
        )

    query = query.order_by(
        Chat.members_count.asc(),
        Chat.name.asc(),
        Chat.id.asc()
    )

    query = query.offset(offset)

    if limit is not None:
        query = query.limit(limit)

    result = await session.scalars(query)

    return list(result.all())


async def get_random_chat(
    session: AsyncSession,
    exclude_chat_id: int | None = None,
) -> Chat | None:
    """Возвращает случайный чат, исключая предыдущий."""

    stmt = select(Chat)

    if exclude_chat_id is not None:
        stmt = stmt.where(Chat.id != exclude_chat_id)

    stmt = stmt.order_by(func.random()).limit(1)

    return await session.scalar(stmt)