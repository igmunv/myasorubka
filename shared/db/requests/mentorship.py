from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.mentorship import MentorshipWaitlist


async def is_user_in_waitlist(
    session: AsyncSession,
    user_id: int,
) -> bool:
    """Проверяет, записан ли пользователь в очередь."""

    entry = await session.get(MentorshipWaitlist, user_id)

    return entry is not None


async def join_waitlist(
    session: AsyncSession,
    user_id: int,
) -> bool:
    """Добавляет пользователя в очередь.

    Возвращает True при успешной записи.
    Возвращает False, если пользователь уже записан.
    """

    stmt = (
        insert(MentorshipWaitlist)
        .values(user_id=user_id)
        .on_conflict_do_nothing(
            index_elements=["user_id"],
        )
        .returning(MentorshipWaitlist.user_id)
    )

    result = await session.execute(stmt)
    inserted_user_id = result.scalar_one_or_none()

    await session.commit()

    return inserted_user_id is not None