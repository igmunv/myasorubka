from sqlalchemy import select, func
from shared.db.models.project import Project, ProjectStatus
from shared.project_url import link_key


async def duplicate_link(session, link, exclude=None, *, reserve=False):
    key = link_key(link)
    if reserve:
        # Serialize competing submissions across both published and proposed links.
        await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))
    query = select(Project.id).where(
        Project.status != ProjectStatus.FAIL,
        (Project.link_key == key) | (Project.pending_key == key),
    )
    if exclude is not None:
        query = query.where(Project.id != exclude)
    return await session.scalar(query.limit(1)) is not None


def finish_edit(project, approved):
    if approved:
        for field in ("name", "link", "subtitle", "summ", "uniq", "category_id", "sub_category_id"):
            setattr(project, field, project.pending_edit[field])
    project.pending_edit = None
    project.pending_key = None
