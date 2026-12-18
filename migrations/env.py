"""Alembic's entry point: runs the migrations in migrations/versions on the app's database."""

from alembic import context

from backend.database import Base, engine


def run_migrations() -> None:
    """
    Run the migrations with the app's own engine, so they go to the database in .env
    (DATABASE_URL, or the SQLite file).

    Returns:
        None
    """
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            # SQLite cannot change or remove a column in place; batch mode copies the table.
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
