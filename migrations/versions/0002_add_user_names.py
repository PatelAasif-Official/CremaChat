"""
Add first_name and last_name to the users table.

Revision: 0002
Before it: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Add the two name columns. Accounts that exist already get an empty name.

    Returns:
        None
    """
    op.add_column("users", sa.Column("first_name", sa.String(60), nullable=False, server_default=""))
    op.add_column("users", sa.Column("last_name", sa.String(60), nullable=False, server_default=""))


def downgrade() -> None:
    """
    Remove the two name columns.

    Returns:
        None
    """
    with op.batch_alter_table("users") as users:
        users.drop_column("last_name")
        users.drop_column("first_name")
