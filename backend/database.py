"""The database connection (SQLite file or PostgreSQL), the tables, and database setup."""

from datetime import datetime

from sqlalchemy import JSON, DateTime, Engine, String, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from backend.config import settings


def __create_engine() -> Engine:
    """
    Connect to the database in settings, with the options that database needs.

    Returns:
        Engine: The SQLAlchemy engine for a SQLite file or a PostgreSQL server.
    """
    url = settings.sqlalchemy_url()
    if url.get_backend_name() == "sqlite":
        # timeout: how many seconds a write waits for another write to finish, before it fails.
        sqlite_engine = create_engine(url, connect_args={"timeout": 15})
        event.listen(sqlite_engine, "connect", __use_wal)
        return sqlite_engine

    return create_engine(
        url,
        # Hosted servers such as Neon close idle connections; check each one before use.
        pool_pre_ping=True,
        pool_recycle=300,
        # No prepared statements: they fail behind a connection pooler (PgBouncer).
        connect_args={"prepare_threshold": None},
    )


def __use_wal(dbapi_connection, connection_record) -> None:
    """
    Turn on write-ahead logging for each new SQLite connection, so that reading the
    chat list does not wait for a reply that is being saved.

    Parameters:
        dbapi_connection (sqlite3.Connection, required): The new connection.
        connection_record (ConnectionPoolEntry, required): Passed by SQLAlchemy; not used.

    Returns:
        None
    """
    dbapi_connection.execute("PRAGMA journal_mode=WAL")


engine = __create_engine()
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
    Create the users and chat_sessions tables when they do not exist, and for SQLite
    the folder of the file (SQLite creates the file itself). Safe to run on every start.

    Returns:
        None
    """
    if engine.dialect.name == "sqlite":
        settings.database_file().parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def lock_for_write(db: Session) -> None:
    """
    On SQLite, take the write lock now, as the first statement of a transaction. Use
    it before a read that is followed by a write of the same row: SQLite has no
    SELECT ... FOR UPDATE, so without this two writers can read the same old value.
    On PostgreSQL this does nothing; read the row with with_for_update=True there.

    Parameters:
        db (Session, required): A session with no statement run yet.

    Returns:
        None
    """
    if engine.dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
