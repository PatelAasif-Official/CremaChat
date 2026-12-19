"""The database connection (SQLite file or PostgreSQL), the tables, and database setup."""

from datetime import datetime

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, Boolean, DateTime, Engine, String, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from backend.config import PROJECT_ROOT, settings


def __create_engine() -> Engine:
    """
    Connect to the database in settings, with the options that database needs.

    Returns:
        Engine: The SQLAlchemy engine for a SQLite file or a PostgreSQL server.
    """
    url = settings.sqlalchemy_url()
    if url.get_backend_name() == "sqlite":
        # SQLite creates the file itself, but not its folder.
        settings.database_file().parent.mkdir(parents=True, exist_ok=True)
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
    # The Hyderabadi mode the user set last in this chat.
    hyderabadi: Mapped[bool] = mapped_column(Boolean, default=False)


class User(Base):
    """
    One account. The password is stored as a hash (see backend/security.py), and
    chat_sessions.user holds the username of the chat's owner.
    A change to a table here needs a migration in migrations/versions.
    """

    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(40), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    # Empty for accounts from before the names were added.
    first_name: Mapped[str] = mapped_column(String(60), default="", server_default="")
    last_name: Mapped[str] = mapped_column(String(60), default="", server_default="")

    @property
    def full_name(self) -> str:
        """
        The first and last name as one text, for example "Asif Patel". The username
        when the account has no name.

        Returns:
            str: The name to show for this account.
        """
        return f"{self.first_name} {self.last_name}".strip() or self.username


def setup_database() -> None:
    """
    Bring the database to the newest layout: run the migrations in migrations/versions
    that this database does not have yet. A new database gets all tables. Safe to run
    on every start.

    Returns:
        None
    """
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")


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
