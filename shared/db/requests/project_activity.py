from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from shared.db.models.project import Project, ProjectStatus
from shared.db.models.project_activity import (
    ProjectFavorite,
    ProjectView,
)


async def register_project_view(
    session: AsyncSession,
    user_id: int,
    project: Project,
) -> None:
    """Регистрирует уникальный просмотр проекта."""

    if project.user_id == user_id:
        return

    stmt = (
        insert(ProjectView)
        .values(
            user_id=user_id,
            project_id=project.id,
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "project_id"]
        )
    )

    await session.execute(stmt)
    await session.commit()


async def is_project_favorite(
    session: AsyncSession,
    user_id: int,
    project_id: int,
) -> bool:
    """Проверяет, находится ли проект в избранном."""

    stmt = select(
        select(ProjectFavorite)
        .where(
            ProjectFavorite.user_id == user_id,
            ProjectFavorite.project_id == project_id,
        )
        .exists()
    )

    return bool(await session.scalar(stmt))


async def add_project_to_favorites(
    session: AsyncSession,
    user_id: int,
    project_id: int,
) -> bool:
    """Добавляет доступный проект в избранное."""

    project_exists = await session.scalar(
        select(Project.id).where(
            Project.id == project_id,
            Project.status.in_([
                ProjectStatus.READY,
                ProjectStatus.ON_BATTLE,
                ProjectStatus.POST_BATTLE,
            ]),
        )
    )

    if project_exists is None:
        return False

    stmt = (
        insert(ProjectFavorite)
        .values(
            user_id=user_id,
            project_id=project_id,
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "project_id"]
        )
    )

    await session.execute(stmt)
    await session.commit()

    return True


async def remove_project_from_favorites(
    session: AsyncSession,
    user_id: int,
    project_id: int,
) -> None:
    """Удаляет проект из избранного."""

    stmt = delete(ProjectFavorite).where(
        ProjectFavorite.user_id == user_id,
        ProjectFavorite.project_id == project_id,
    )

    await session.execute(stmt)
    await session.commit()


async def get_project_statistics(
    session: AsyncSession,
    project_id: int,
) -> tuple[int, int]:
    """Возвращает количество просмотров и добавлений в избранное."""

    views_count = (
        select(func.count())
        .select_from(ProjectView)
        .where(ProjectView.project_id == project_id)
        .scalar_subquery()
    )

    favorites_count = (
        select(func.count())
        .select_from(ProjectFavorite)
        .where(ProjectFavorite.project_id == project_id)
        .scalar_subquery()
    )

    stmt = select(views_count, favorites_count)

    result = await session.execute(stmt)
    views, favorites = result.one()

    return views, favorites


async def get_favorite_project(
    session: AsyncSession,
    user_id: int,
    index: int = 0,
) -> tuple[Project | None, int, int]:
    """Возвращает избранный проект с пагинацией."""

    filters = [
        ProjectFavorite.user_id == user_id,
        Project.status.in_([
            ProjectStatus.READY,
            ProjectStatus.ON_BATTLE,
            ProjectStatus.POST_BATTLE,
        ]),
    ]

    total = await session.scalar(
        select(func.count())
        .select_from(ProjectFavorite)
        .join(Project, Project.id == ProjectFavorite.project_id)
        .where(*filters)
    ) or 0

    if not total:
        return None, 0, 0

    index = max(0, min(index, total - 1))

    stmt = (
        select(Project)
        .join(
            ProjectFavorite,
            ProjectFavorite.project_id == Project.id,
        )
        .options(
            joinedload(Project.category),
            joinedload(Project.sub_category),
            joinedload(Project.user),
        )
        .where(*filters)
        .order_by(
            ProjectFavorite.created_at.desc(),
            Project.id.desc(),
        )
        .offset(index)
        .limit(1)
    )

    return await session.scalar(stmt), index, total