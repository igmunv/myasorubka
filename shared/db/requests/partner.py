from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.partner import Partner


async def get_active_partners(session: AsyncSession) -> list[Partner]:
    """Возвращает активных партнёров в порядке отображения."""

    query = (
        select(Partner)
        .where(Partner.is_active.is_(True))
        .order_by(Partner.position, Partner.id)
    )

    result = await session.scalars(query)
    return list(result.all())