"""MySQL/MariaDB connection, the ChatSession table, and database setup."""

import re
from datetime import datetime

from sqlalchemy import JSON, DateTime, String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from backend.config import settings

# pool_pre_ping reconnects after MySQL drops idle connections (wait_timeout).
engine = create_engine(settings.database_url(), pool_pre_ping=True, pool_recycle=3600)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for CremaChat tables."""


class ChatSession(Base):
    """
    One chat, like the Crema Assistant DocType in Frappe: who owns it, when it
    started, and its messages (chat_memory) as JSON [{"role": ..., "content": ...}].
    The system prompt is not stored; it is added when the model is called.
    """

    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user: Mapped[str] = mapped_column(String(140), index=True)
    title: Mapped[str] = mapped_column(String(140))
    session_started: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    chat_memory: Mapped[list] = mapped_column(JSON)


def setup_database() -> None:
    """
    Create the database (utf8mb4) and the chat_sessions table when they do not
    exist. Safe to run on every start.

    Returns:
        None
    """
    __create_database()
    Base.metadata.create_all(engine)


def __create_database() -> None:
    """
    Run CREATE DATABASE IF NOT EXISTS for settings.mysql_db.

    Returns:
        None
    """
    # A database name cannot be a bound parameter, so allow only safe characters.
    if not re.fullmatch(r"\w+", settings.mysql_db):
        raise ValueError(f"MYSQL_DB must contain only letters, digits and _: {settings.mysql_db!r}")

    server = create_engine(settings.database_url(with_database=False))
    try:
        with server.begin() as connection:
            connection.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_db}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        server.dispose()
