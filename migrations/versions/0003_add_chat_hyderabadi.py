"""
Add hyderabadi to the chat_sessions table: the Hyderabadi mode of each chat.

Revision: 0003
Before it: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Add the column. Chats that exist already get the mode off.

    Returns:
        None
    """
    op.add_column(
        "chat_sessions",
        sa.Column("hyderabadi", sa.Boolean, nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    """
    Remove the column.

    Returns:
        None
    """
    with op.batch_alter_table("chat_sessions") as chat_sessions:
        chat_sessions.drop_column("hyderabadi")
