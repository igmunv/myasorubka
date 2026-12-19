from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.user_activity import UserActivity


async def register_user_activity(
    session: AsyncSession,
    user_id: int
) -> None:
    """Регистрирует активность пользователя один раз в сутки по UTC."""

    today = datetime.now(timezone.utc).date()

    stmt = (
        insert(UserActivity)
        .values(
            user_id=user_id,
            date=today
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "date"]
        )
    )

    await session.execute(stmt)
    await session.commit()