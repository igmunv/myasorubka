from typing import Optional

from sqlalchemy import desc, func, not_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from shared.db.models.user import User, UserStatus, UserRole


async def get_next_waiting_user(session: AsyncSession) -> Optional[User]:
    stmt = (
        select(User)
        .where(User.status == UserStatus.WAIT)
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_all_user_ids(session: AsyncSession) -> list[int]:
    result = await session.execute(select(User.id))
    return list(result.scalars().all())


async def update_user_role(
    db_session: AsyncSession,
    user: User,
    role: UserRole
) -> None:
    user.role = role
    await db_session.commit()


async def get_user_by_id(
    session: AsyncSession,
    user_id: int
) -> User | None:
    return await session.get(User, user_id)