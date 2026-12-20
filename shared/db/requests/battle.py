from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from shared.db.models.project import Project, ProjectStatus
from shared.db.models.battle import Battle, BattleProject, BattleStatus, BattleWinner
from shared.db.models.user import User, UserStatus
from shared.db.models.project import Project

import datetime
from collections.abc import Sequence


async def create_battle(
    session: AsyncSession,
    number: int,
    category_id: int,
    project_ids: Sequence[int],
    theme: str | None = None,
    sub_category_id: int | None = None
) -> Battle:

    # в каком порядке пришли проекты в project_ids такой position у проекта и будет

    unique_project_ids = list(dict.fromkeys(project_ids))

    # Recheck under lock: the selection may be stale by the time we publish.
    eligible = await session.scalars(
        select(Project.id).where(Project.id.in_(unique_project_ids),
                                 Project.status == ProjectStatus.READY,
                                 ~Project.battle_links.any())
        .order_by(Project.id).with_for_update()
    )
    if set(eligible) != set(unique_project_ids):
        raise ValueError("Состав батла устарел. Повтори отбор проектов.")

    battle = Battle(
        number=number,
        theme=theme,
        category_id=category_id,
        sub_category_id=sub_category_id,
        project_links=[
            BattleProject(project_id=project_id, position=pos)
            for pos, project_id in enumerate(unique_project_ids, start=1)
        ],
    )

    session.add(battle)

    if unique_project_ids:
        await session.execute(
            update(Project)
            .where(Project.id.in_(unique_project_ids))
            .values(status=ProjectStatus.ON_BATTLE)
        )

    await session.flush()
    await session.commit()
    await session.refresh(battle)
    return battle


async def get_latest_active_battle(session: AsyncSession) -> Battle | None:
    """ Возвращает последний активный батл """
    stmt = (
        select(Battle)
        .options(
            selectinload(Battle.project_links).selectinload(BattleProject.project).selectinload(Project.user),
        )
        .order_by(Battle.published_at.desc(), Battle.id.desc())
        .where(Battle.status == BattleStatus.ACTIVE)
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_latest_finished_battle(session: AsyncSession) -> Battle | None:
    """ Возвращает последний завершенный батл """
    stmt = (
        select(Battle)
        .options(
            selectinload(Battle.project_links).selectinload(BattleProject.project).selectinload(Project.user),
        )
        .order_by(Battle.published_at.desc(), Battle.id.desc())
        .where(Battle.status == BattleStatus.FINISHED)
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def count_battle_projects_by_category(
    session: AsyncSession,
    category_id: int,
) -> int:
    """Возвращает общее количество записей в battle_projects для батлов с заданным category_id."""
    stmt = (
        select(func.count())
        .select_from(BattleProject)
        .join(Battle, Battle.id == BattleProject.battle_id)
        .where(Battle.category_id == category_id)
    )
    result = await session.execute(stmt)
    return result.scalar_one()


async def count_battle_projects_by_sub_category(
    session: AsyncSession,
    sub_category_id: int,
) -> int:
    """Возвращает общее количество записей в battle_projects для батлов с заданным sub_category_id."""
    stmt = (
        select(func.count())
        .select_from(BattleProject)
        .join(Battle, Battle.id == BattleProject.battle_id)
        .where(Battle.sub_category_id == sub_category_id)
    )
    result = await session.execute(stmt)
    return result.scalar_one()


async def count_user_battle_participations(
    session: AsyncSession,
    user: User,
) -> int:
    """Возвращает количество участий проектов пользователя в батлах."""
    stmt = (
        select(func.count(BattleProject.battle_id))
        .select_from(BattleProject)
        .join(Project, Project.id == BattleProject.project_id)
        .where(Project.user_id == user.id)
    )
    result = await session.execute(stmt)
    return result.scalar_one()


async def get_battle_users(
    session: AsyncSession,
    battle: Battle,
) -> list[User]:
    """Возвращает уникальных пользователей (авторов проектов), участвовавших в батле."""
    stmt = (
        select(User)
        .join(Project, Project.user_id == User.id)
        .join(BattleProject, BattleProject.project_id == Project.id)
        .where(BattleProject.battle_id == battle.id)
        .distinct()
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_battle_winners(session: AsyncSession) -> list[BattleWinner]:
    stmt = (
        select(BattleWinner)
        .join(BattleWinner.project)
        .join(Project.user)
        .where(User.status == UserStatus.READY)
        .options(
            selectinload(BattleWinner.project).selectinload(Project.user)
        )
        .order_by(BattleWinner.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def add_battle_winner(
    session: AsyncSession,
    battle_id: int,
    project_id: int,
) -> BattleWinner | None:
    stmt = (
        pg_insert(BattleWinner)
        .values(battle_id=battle_id, project_id=project_id)
        .on_conflict_do_nothing(index_elements=["battle_id", "project_id"])
        .returning(BattleWinner)
    )
    result = await session.execute(stmt)
    winner = result.scalar_one_or_none()

    # Если запись уже существовала, returning вернёт None — дочитываем её при необходимости
    if winner is None:
        existing = await session.execute(
            select(BattleWinner).where(
                BattleWinner.battle_id == battle_id,
                BattleWinner.project_id == project_id,
            )
        )
        winner = existing.scalar_one_or_none()

    return winner