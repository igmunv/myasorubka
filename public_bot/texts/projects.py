import html
from shared.db.models.project import Project


def project_info(project: Project):
    return (
        f"Проект: {project.name}"
    )

PROJECTS_EMPTY = (
    "🦗 Проектов пока что нет..."
)