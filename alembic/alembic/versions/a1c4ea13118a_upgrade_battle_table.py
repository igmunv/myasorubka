"""upgrade battle table

Revision ID: a1c4ea13118a
Revises: 8fb9a6e353ed
Create Date: 2026-12-05 20:37:01.112885

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c4ea13118a'
down_revision: Union[str, Sequence[str], None] = '8fb9a6e353ed'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    battle_status = sa.Enum('DRAFT', 'ACTIVE', 'FINISHED', name='battlestatus')
    battle_status.create(op.get_bind(), checkfirst=True)

    op.add_column('battles', sa.Column('review_post_id', sa.Integer(), nullable=True))
    op.add_column('battles', sa.Column('poll_post_id', sa.Integer(), nullable=True))
    op.add_column(
        'battles',
        sa.Column(
            'status',
            battle_status,
            nullable=False,
            server_default='DRAFT'
        ),
    )
    op.add_column(
        'battles',
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
    )
    op.add_column('battles', sa.Column('published_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('battles', sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True))
    op.drop_column('battles', 'link')
    op.drop_column('battles', 'date')


def downgrade() -> None:
    """Downgrade schema."""
    battle_status = sa.Enum('DRAFT', 'ACTIVE', 'FINISHED', name='battlestatus')

    op.add_column('battles', sa.Column('date', sa.DATE(), autoincrement=False, nullable=False))
    op.add_column('battles', sa.Column('link', sa.TEXT(), autoincrement=False, nullable=False))
    op.drop_column('battles', 'ends_at')
    op.drop_column('battles', 'published_at')
    op.drop_column('battles', 'created_at')
    op.drop_column('battles', 'status')
    op.drop_column('battles', 'poll_post_id')
    op.drop_column('battles', 'review_post_id')

    battle_status.drop(op.get_bind(), checkfirst=True)
