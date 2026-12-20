"""Автор может выбрать одобренное предложение вместо проекта."""
from alembic import op
import sqlalchemy as sa

revision = "b80d475e93ac"
down_revision = "a6c914ef80bd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exchange_ideas", sa.Column("selected_post", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_idea_solution", "exchange_ideas", "exchange_posts",
                          ["selected_post"], ["id"], ondelete="SET NULL")
    op.create_check_constraint("ck_idea_one_solution", "exchange_ideas",
                               "selected IS NULL OR selected_post IS NULL")


def downgrade() -> None:
    op.drop_constraint("ck_idea_one_solution", "exchange_ideas", type_="check")
    op.drop_constraint("fk_idea_solution", "exchange_ideas", type_="foreignkey")
    op.drop_column("exchange_ideas", "selected_post")
