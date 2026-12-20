"""Allow a catalog project to solve multiple ideas."""
from alembic import op
import sqlalchemy as sa

revision = "ce5ad9b182f0"
down_revision = "d7e130bed421"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "exchange_recommendations",
        sa.Column("idea", sa.Integer(), sa.ForeignKey("exchange_ideas.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("project", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("suggested_by", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    op.create_index("ix_exchange_recommendations_project", "exchange_recommendations", ["project"])


def downgrade():
    op.drop_table("exchange_recommendations")
