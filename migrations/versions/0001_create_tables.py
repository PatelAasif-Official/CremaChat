"""
Create the users and chat_sessions tables.

Revision: 0001
Before it: none
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Create the two tables. A database from before the migrations has them already
    (the app created them on start), so each table is created only when it is missing.

    Returns:
        None
    """
    existing = sa.inspect(op.get_bind()).get_table_names()

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("username", sa.String(40), primary_key=True),
            sa.Column("password_hash", sa.String(200), nullable=False),
            sa.Column("created_at", sa.DateTime, nullable=False),
        )

    if "chat_sessions" not in existing:
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("user", sa.String(140), nullable=False),
            sa.Column("title", sa.String(140), nullable=False),
            sa.Column("session_started", sa.DateTime, nullable=False),
            sa.Column("updated_at", sa.DateTime, nullable=False),
            sa.Column("chat_memory", sa.JSON, nullable=False),
        )
        op.create_index("ix_chat_sessions_user", "chat_sessions", ["user"])
        op.create_index("ix_chat_sessions_updated_at", "chat_sessions", ["updated_at"])


def downgrade() -> None:
    """
    Remove both tables, with all accounts and chats.

    Returns:
        None
    """
    op.drop_table("chat_sessions")
    op.drop_table("users")
