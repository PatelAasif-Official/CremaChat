"""The SQLite connection, the ChatSession table, and database setup."""

from datetime import datetime

from sqlalchemy import JSON, DateTime, String, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from backend.config import settings

# timeout: how many seconds a write waits for another write to finish, before it fails.
engine = create_engine(settings.database_url(), connect_args={"timeout": 15})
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


class User(Base):
    """
    One account. The password is stored as a hash (see backend/security.py), and
    chat_sessions.user holds the username of the chat's owner.
    """

    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(40), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime)


def setup_database() -> None:
    """
    Create the SQLite file's folder and the users and chat_sessions tables when they do not
    exist. SQLite creates the file itself. Safe to run on every start.

    Returns:
        None
    """
    settings.database_file().parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def lock_for_write(db: Session) -> None:
    """
    Take SQLite's write lock now, as the first statement of a transaction. Use it
    before a read that is followed by a write of the same row: SQLite has no
    SELECT ... FOR UPDATE, so without this two writers can read the same old value.

    Parameters:
        db (Session, required): A session with no statement run yet.

    Returns:
        None
    """
    db.execute(text("BEGIN IMMEDIATE"))


@event.listens_for(engine, "connect")
def __use_wal(dbapi_connection, connection_record) -> None:
    """
    Turn on write-ahead logging for each new connection, so that reading the chat
    list does not wait for a reply that is being saved.

    Parameters:
        dbapi_connection (sqlite3.Connection, required): The new connection.
        connection_record (ConnectionPoolEntry, required): Passed by SQLAlchemy; not used.

    Returns:
        None
    """
    dbapi_connection.execute("PRAGMA journal_mode=WAL")
