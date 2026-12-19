"""Keep approved cards visible during post-battle review."""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from alembic import op
from shared.project_url import link_key

revision = "d7e130bed421"
down_revision = "5d32d8f69ef6"


def upgrade():
    op.add_column("projects", sa.Column("pending_edit", JSONB()))
    op.add_column("projects", sa.Column("link_key", sa.Text()))
    op.add_column("projects", sa.Column("pending_key", sa.Text()))
    db = op.get_bind()
    rows = db.execute(sa.text("SELECT id, link FROM projects")).all()
    if rows:
        db.execute(sa.text("UPDATE projects SET link_key=:key WHERE id=:id"),
                   [{"key": link_key(link), "id": pid} for pid, link in rows])
    op.alter_column("projects", "link_key", nullable=False)
    for col in ("link_key", "pending_key"):
        op.create_index("ix_projects_" + col, "projects", [col])


def downgrade():
    for col in ("pending_key", "link_key", "pending_edit"):
        op.drop_column("projects", col)
