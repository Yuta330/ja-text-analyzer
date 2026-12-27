"""実行した回数の代わりに、workerの子プロセスが落ちた回数を数える"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("jobs", "attempts")
    op.add_column("jobs", sa.Column("crashes", sa.Integer, nullable=False, server_default="0"))
    op.alter_column("jobs", "crashes", existing_type=sa.Integer, existing_nullable=False, server_default=None)


def downgrade() -> None:
    op.alter_column("jobs", "crashes", new_column_name="attempts", existing_type=sa.Integer, existing_nullable=False)
