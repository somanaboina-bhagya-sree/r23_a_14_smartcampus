"""add users.roll_no (student login by roll number)
Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    insp = sa.inspect(op.get_bind())
    if 'roll_no' not in {c['name'] for c in insp.get_columns('users')}:
        op.add_column('users', sa.Column('roll_no', sa.String(length=30), nullable=True))
    if 'ix_users_roll_no' not in {i['name'] for i in insp.get_indexes('users')}:
        op.create_index('ix_users_roll_no', 'users', ['roll_no'], unique=True)


def downgrade():
    op.drop_index('ix_users_roll_no', table_name='users')
    op.drop_column('users', 'roll_no')
