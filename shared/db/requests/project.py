from typing import Optional
from shared.db.requests.project_edits import duplicate_link

from sqlalchemy import desc, func, not_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from shared.db.models.project import Category, Project, ProjectStatus, SubCategory
from shared.db.models.user import User, UserStatus


async def get_all_categories(session: AsyncSession) -> list[dict]:
    """Получить все общие категории в виде списка словарей."""
    result = await session.execute(
        select(Category.id, Category.name)
    )
    
    # превращает каждую строчку результата в словарь id: name
    return [dict(row) for row in result.mappings().all()]


async def get_subcategories_by_category(session: AsyncSession, category_id: int) -> list[dict]:
    """Получить все подкатегории определенной категории в виде списка словарей."""
    
    stmt = select(
        SubCategory.id, 
        SubCategory.name, 
        SubCategory.desc
    ).where(
        SubCategory.category_id == category_id
    )
    
    result = await session.execute(stmt)
    
    # Превращаем результат в список словарей как в друг функции id: name
    return [dict(row) for row in result.mappings().all()]


async def get_user_project(session: AsyncSession, user_id: int) -> Project | None:
    """Возвращает проект пользователя или None, если проекта нет."""
    stmt = select(Project).where(
        Project.user_id == user_id,
        # Если проект может быть удален/отклонен,
        # раскомментируй проверку активного статуса:
        # Project.status.in_(["draft", "moderation", "in_queue"])
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


# Прилетел новый проект
async def create_new_project(
    session: AsyncSession, 
    user_id: int, 
    category_id: int, 
    sub_category_id: int,
    name: str,
    link: str,
    subtitle: str,
    summ: str,
    uniq: str
):

    if await duplicate_link(session, link, reserve=True):
        raise ValueError("Проект с такой ссылкой уже есть")
    new_project = Project(
        name=name,
        link=link,
        subtitle=subtitle,
        summ=summ,
        uniq=uniq,
        status=ProjectStatus.WAIT,
        user_id=user_id,
        category_id=category_id,
        sub_category_id=sub_category_id
    )

    session.add(new_project)

    await session.commit()

    await session.refresh(new_project)

    return new_project

# Человек обновил инфу о проекте
async def update_project(
    session: AsyncSession,
    project_id: int,
    name: Optional[str] = None,
    link: Optional[str] = None,
    subtitle: Optional[str] = None,
    summ: Optional[str] = None,
    uniq: Optional[str] = None,
    status: Optional[ProjectStatus] = None,
) -> Optional[Project]:

    project = await session.get(Project, project_id, with_for_update=True, populate_existing=True)
    if not project or project.status not in (ProjectStatus.READY, ProjectStatus.FAIL):
        return None
    if await duplicate_link(session, link or project.link, project_id, reserve=True):
        raise ValueError("Проект с такой ссылкой уже есть")
    
    if name is not None:
        project.name = name
    if link is not None:
        project.link = link
    if subtitle is not None:
        project.subtitle = subtitle
    if summ is not None:
        project.summ = summ
    if uniq is not None:
        project.uniq = uniq
    if status is not None:
        project.status = ProjectStatus.WAIT

    await session.commit()

    await session.refresh(project)

    return project


async def get_user_projects_count(session, user_id: int) -> int:
    stmt = (
        select(func.count(Project.id))
        .where(Project.user_id == user_id)
        .where(Project.status != ProjectStatus.POST_BATTLE)
        )
    result = await session.execute(stmt)
    return result.scalar_one()


async def get_user_projects(session: AsyncSession, user_id: int) -> list[Project]:
    stmt = (
        select(Project)
        .where(Project.user_id == user_id)
        .order_by(Project.id.desc())
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_all_projects(session: AsyncSession) -> list[Project]:
    """ Возвращает проекты прошедшие модерацию """
    stmt = (
        select(Project)
        .where(
            not_(Project.status.in_([ProjectStatus.FAIL, ProjectStatus.WAIT]))
        )
        .order_by(desc(Project.created_at))  # Сортировка по убыванию (новые сверху)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_projects_ready_battle(session: AsyncSession) -> list[Project]:
    """ Возвращает проекты готовые к батлу """
    stmt = (
        select(Project)
        .options(
            selectinload(Project.user),
            selectinload(Project.category),
            selectinload(Project.sub_category)
            )
        .where(
            Project.status == ProjectStatus.READY, ~Project.battle_links.any()
        )
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_next_waiting_project(session: AsyncSession) -> Optional[Project]:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.user),
            selectinload(Project.category),
            selectinload(Project.sub_category),
        )
        .where(Project.awaiting_review())
        .order_by(Project.created_at.asc(), Project.id.asc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_projects(
    session: AsyncSession,
    offset: int = 0,
    limit: int = 1
) -> list[Project]:

    stmt = (
        select(Project)
        .where(
            not_(Project.status.in_([ProjectStatus.FAIL, ProjectStatus.WAIT]))
        )
        .order_by(Project.created_at.asc(), Project.id.asc())
        .offset(offset)
        .limit(limit)
    )

    result = await session.scalars(stmt)

    return list(result.all())


async def get_projects_count(session: AsyncSession) -> int:

    stmt = (
        select(func.count(Project.id))
        .where(
            not_(Project.status.in_([ProjectStatus.FAIL, ProjectStatus.WAIT]))
        )
        )

    return await session.scalar(stmt) or 0


async def get_catalog_project(
    session: AsyncSession,
    index: int = 0,
    category_id: int | None = None,
    sub_category_id: int | None = None,
) -> tuple[Project | None, int, int]:
    """Возвращает проект, текущий индекс и количество проектов."""

    filters = [
        Project.status.in_([
            ProjectStatus.READY,
            ProjectStatus.ON_BATTLE,
            ProjectStatus.POST_BATTLE,
        ])
    ]

    if category_id is not None:
        filters.append(Project.category_id == category_id)

    if sub_category_id is not None:
        filters.append(Project.sub_category_id == sub_category_id)

    total = await session.scalar(
        select(func.count(Project.id)).where(*filters)
    ) or 0

    if not total:
        return None, 0, 0

    index = max(0, min(index, total - 1))

    stmt = (
        select(Project)
        .options(
            joinedload(Project.category),
            joinedload(Project.sub_category),
            joinedload(Project.user),
        )
        .where(*filters)
        .order_by(Project.created_at.desc(), Project.id.asc())
        .offset(index)
        .limit(1)
    )

    return await session.scalar(stmt), index, total


async def get_random_project(
    session: AsyncSession,
    exclude_project_id: int | None = None,
) -> Project | None:
    """Возвращает случайный проект, прошедший модерацию."""

    stmt = (
        select(Project)
        .options(
            joinedload(Project.category),
            joinedload(Project.sub_category),
            joinedload(Project.user),
        )
        .where(
            Project.status.in_([
                ProjectStatus.READY,
                ProjectStatus.ON_BATTLE,
                ProjectStatus.POST_BATTLE,
            ])
        )
    )

    if exclude_project_id is not None:
        stmt = stmt.where(Project.id != exclude_project_id)

    stmt = stmt.order_by(func.random()).limit(1)

    return await session.scalar(stmt)