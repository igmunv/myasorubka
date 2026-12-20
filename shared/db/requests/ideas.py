from sqlalchemy import Row, delete, select, text
from shared.db.models.ideas import Idea, IdeaPost, IdeaPostStatus, IdeaProject, IdeaStatus, IdeaWork
from shared.db.models.project import Project, ProjectStatus
from sqlalchemy.ext.asyncio import AsyncSession


# Один проект может быть и рекомендацией, и авторской реализацией.
# UNION исключает повтор пары при подсчёте и листании.
SOLUTION_PROJECTS = """(
    SELECT idea, project, MAX(created_at) AS created_at
    FROM (
        SELECT idea, project, created_at FROM exchange_projects
        UNION ALL
        SELECT idea, project, created_at FROM exchange_recommendations
    ) AS combined
    GROUP BY idea, project
)"""


async def recommend_project(db: AsyncSession, idea: int, project: int, uid: int) -> bool | None:
    """None — недоступно, False — уже есть, True — создана новая связь."""
    if not await active(db, idea):
        return None
    visible = await first(db, """
        SELECT id FROM projects WHERE id=:project
        AND status IN ('READY','ON_BATTLE','POST_BATTLE') FOR SHARE
    """, project=project)
    if not visible:
        await db.rollback()
        return None
    added = await first(db, """
        INSERT INTO exchange_recommendations(idea, project, suggested_by)
        SELECT :idea, :project, :uid
        WHERE NOT EXISTS (
            SELECT 1 FROM exchange_projects WHERE idea=:idea AND project=:project
        )
        ON CONFLICT (idea, project) DO NOTHING RETURNING project
    """, idea=idea, project=project, uid=uid)
    await db.commit()
    return added is not None


async def first(db, sql, **params):
    return (await db.execute(text(sql), params)).first()


async def page(
    db: AsyncSession, scope: str, uid: int, cursor: int = 0, direction: str = "next",
) -> Row | None:
    """Нумеруем весь доступный раздел до применения курсора текущей карточки."""
    condition = {
        "done": f"""i.status='closed' AND (
            EXISTS (SELECT 1 FROM projects p
                    JOIN {SOLUTION_PROJECTS} binding ON binding.project=p.id
                    WHERE p.id=i.selected AND binding.idea=i.id
                    AND p.status IN ('READY','ON_BATTLE','POST_BATTLE'))
            OR EXISTS (SELECT 1 FROM exchange_posts s WHERE s.id=i.selected_post
                       AND s.idea=i.id AND s.status='open' AND s.kind='link')
        )""",
        "all": "status='open'",
        "mine": "author=:uid AND status IN ('wait', 'open')",
        "work": "status='open' AND EXISTS (SELECT 1 FROM exchange_work WHERE idea=i.id AND developer=:uid)",
    }[scope]
    order, op = ("ASC", ">") if direction == "prev" else ("DESC", "<")
    bound = f"AND i.id {op} :cursor" if cursor else ""
    if direction == "same":
        bound = "AND i.id=:cursor"
    return await first(db, f"""
        WITH numbered AS (
            SELECT i.id, row_number() OVER (ORDER BY i.id DESC) AS position,
                   count(*) OVER () AS total
            FROM exchange_ideas i WHERE {condition}
        )
        SELECT i.*, numbered.position, numbered.total,
        EXISTS (SELECT 1 FROM exchange_work WHERE idea=i.id AND developer=:uid) AS is_taken_by_me,
        (SELECT value FROM exchange_votes WHERE idea=i.id AND voter=:uid) AS my_vote,
        (SELECT count(*) FROM exchange_votes WHERE idea=i.id AND value=1) likes,
        (SELECT count(*) FROM exchange_votes WHERE idea=i.id AND value=-1) dislikes,
        (SELECT count(*) FROM exchange_work WHERE idea=i.id) taken,
        (SELECT count(*) FROM exchange_posts WHERE idea=i.id AND kind='note' AND status='open') notes,
        (SELECT count(*) FROM exchange_posts WHERE idea=i.id AND kind='link' AND status='open')
        + (SELECT count(*) FROM {SOLUTION_PROJECTS} x JOIN projects p ON p.id=x.project
           WHERE x.idea=i.id AND p.status IN ('READY','ON_BATTLE','POST_BATTLE')) AS links
        FROM numbered JOIN exchange_ideas i USING (id)
        WHERE TRUE {bound} ORDER BY i.id {order} LIMIT 1
    """, uid=uid, cursor=cursor)


async def active(db, idea):
    return await first(db, "SELECT author FROM exchange_ideas WHERE id=:i AND status='open' FOR UPDATE", i=idea)


async def vote(db, idea, uid, value):
    # Caller holds the idea row lock until commit.
    old = await first(db, "DELETE FROM exchange_votes WHERE idea=:i AND voter=:u RETURNING value", i=idea, u=uid)
    if not old or old.value != value:
        await db.execute(text("INSERT INTO exchange_votes(idea,voter,value) VALUES(:i,:u,:v)"),
                         dict(i=idea, u=uid, v=value))


async def submit(db, uid, data):
    if data["kind"] == "idea":
        sql = """INSERT INTO exchange_ideas(author,title,body,token)
                 VALUES(:uid,:title,:body,:token) ON CONFLICT(token) DO NOTHING RETURNING id"""
    else:
        if not await active(db, data["idea"]):
            return False
        sql = """INSERT INTO exchange_posts(author,idea,kind,body,token)
                 VALUES(:uid,:idea,:kind,:body,:token) ON CONFLICT(token) DO NOTHING RETURNING id"""
    result = await db.execute(text(sql), dict(data, uid=uid))
    await db.commit()
    return result.scalar_one_or_none()


async def projects(db, idea):
    return (await db.execute(text(f"""
        SELECT p.id,p.name,p.link FROM {SOLUTION_PROJECTS} x JOIN projects p ON p.id=x.project
        WHERE x.idea=:i AND p.status IN ('READY','ON_BATTLE','POST_BATTLE')
        ORDER BY p.id DESC"""), dict(i=idea))).all()


async def leave_development(db: AsyncSession, idea_id: int, developer_id: int) -> bool:
    """Снимаем участие только текущего разработчика. Связи проектов не меняем."""
    statement = (
        delete(IdeaWork)
        .where(IdeaWork.idea == idea_id, IdeaWork.developer == developer_id)
        .returning(IdeaWork.idea)
    )
    return await db.scalar(statement) is not None


async def available(
    db: AsyncSession, uid: int, editing_project_id: int | None = None,
) -> list[Row]:
    """Выбираем взятые идеи без действующего проекта этого разработчика."""
    # Собственная привязка редактируемого проекта не занимает его же вариант.
    already_linked = (
        select(IdeaProject.project)
        .join(Project, Project.id == IdeaProject.project)
        .where(
            IdeaProject.idea == Idea.id,
            Project.user_id == uid,
            Project.status != ProjectStatus.FAIL,
            Project.id != editing_project_id if editing_project_id is not None else True,
        )
        .exists()
    )

    query = (
        select(Idea.id, Idea.title)
        .join(IdeaWork, IdeaWork.idea == Idea.id)
        .where(IdeaWork.developer == uid, Idea.status == IdeaStatus.OPEN, ~already_linked)
        .order_by(Idea.id.desc())
    )
    return list((await db.execute(query)).all())


async def approved_implementation(
    session: AsyncSession, idea_id: int, project_id: int,
) -> Project | None:
    """Проверяем актуальную привязку и видимость проекта при открытии уведомления."""
    linked = await first(session, f"""
        SELECT p.id FROM {SOLUTION_PROJECTS} x JOIN projects p ON p.id=x.project
        WHERE x.idea=:idea AND p.id=:project
          AND p.status IN ('READY','ON_BATTLE','POST_BATTLE')
    """, idea=idea_id, project=project_id)
    return await session.get(Project, project_id, populate_existing=True) if linked else None


async def solution_page(
    session: AsyncSession,
    idea_id: int,
    offset: int,
    exclude_project: int = 0,
) -> Row | None:
    """Возвращает решения идеи, начиная с самых новых."""
    return await first(session, f"""
        WITH options AS (
            SELECT
                p.id,
                'project' AS kind,
                NULL::text AS body,
                x.created_at
            FROM {SOLUTION_PROJECTS} x
            JOIN projects p ON p.id=x.project
            WHERE x.idea=:idea AND p.id != :excluded
              AND p.status IN ('READY','ON_BATTLE','POST_BATTLE')

            UNION ALL

            SELECT
                id,
                'link' AS kind,
                body,
                created_at
            FROM exchange_posts
            WHERE idea=:idea AND status='open' AND kind='link'
        )
        SELECT id, kind, body, count(*) OVER () AS total
        FROM options
        ORDER BY created_at DESC, kind DESC, id DESC
        LIMIT 1 OFFSET :offset
    """, idea=idea_id, excluded=exclude_project, offset=offset)


async def finish_idea(
    session: AsyncSession, idea_id: int, author_id: int, project_id: int | None = None,
    post_id: int | None = None,
) -> bool:
    """Проверяем права и выбранное решение под блокировкой до закрытия идеи."""
    idea = await session.scalar(select(Idea).where(
        Idea.id == idea_id, Idea.author == author_id, Idea.status == IdeaStatus.OPEN,
    ).with_for_update().execution_options(populate_existing=True))
    if idea is None or (project_id and post_id):
        return False

    if project_id and not await approved_implementation(session, idea_id, project_id):
        return False
    if post_id:
        approved = await session.scalar(select(IdeaPost.id).where(
            IdeaPost.id == post_id, IdeaPost.idea == idea_id,
            IdeaPost.kind == "link", IdeaPost.status == IdeaPostStatus.OPEN,
        ))
        if not approved:
            return False

    idea.status = IdeaStatus.CLOSED
    idea.selected = project_id
    idea.selected_post = post_id
    await session.commit()
    return True
