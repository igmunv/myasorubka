"""Перевод статусов биржи на PostgreSQL ENUM без изменения значений."""

from alembic import op
from sqlalchemy.dialects.postgresql import ENUM

revision = "a6c914ef80bd"
down_revision = "f2b730dbc914"
branch_labels = None
depends_on = None

# Фиксируем значения в миграции независимо от будущих изменений моделей.
STATUS_TYPES = (
    ("exchange_ideas", ENUM("wait", "open", "fail", "closed", name="exchange_idea_status")),
    ("exchange_posts", ENUM("wait", "open", "fail", name="exchange_post_status")),
)


def upgrade() -> None:
    """Снимаем старые ограничения и приводим статусы к соответствующим типам."""
    for table, status_type in STATUS_TYPES:
        status_type.create(op.get_bind())
        op.drop_constraint(f"{table}_status_check", table, type_="check")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status DROP DEFAULT")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status TYPE {status_type.name} "
                   f"USING status::text::{status_type.name}")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status SET DEFAULT 'wait'")


def downgrade() -> None:
    """Возвращаем текстовые поля, исходные ограничения и значения по умолчанию."""
    for table, status_type in reversed(STATUS_TYPES):
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status DROP DEFAULT")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status TYPE text USING status::text")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN status SET DEFAULT 'wait'")
        values = ", ".join(f"'{label}'" for label in status_type.enums)
        op.create_check_constraint(f"{table}_status_check", table, f"status IN ({values})")
        status_type.drop(op.get_bind())
