from datetime import datetime

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models.section_click import (
    SectionClick,
    SectionName,
)
from shared.db.models.user import UserRole


async def register_section_click(
    session: AsyncSession,
    section: SectionName,
    role: UserRole,
    created_at: datetime,
) -> None:
    """Регистрирует нажатие на раздел без идентификатора пользователя."""

    stmt = insert(SectionClick).values(
        section=section.value,
        role=role.value,
        created_at=created_at,
    )

    await session.execute(stmt)
    await session.commit()