# Alembic Configuration
# This file is used by Alembic to configure database migrations

import os
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.config import get_settings

config = None  # Will be set by alembic


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    from alembic import context

    settings = get_settings()
    url = settings.database_url

    context.configure(
        url=url,
        target_metadata=None,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    from alembic import context
    from app.database.connection import engine
    from app.models.database import Base

    async def run_async_migrations() -> None:
        async with engine.connect() as connection:
            await connection.run_sync(do_run_migrations)

    def do_run_migrations(connection) -> None:
        context.configure(connection=connection, target_metadata=Base.metadata)

        with context.begin_transaction():
            context.run_migrations()

    import asyncio

    asyncio.run(run_async_migrations())


# This is the entry point for alembic
if __name__ == "__main__":
    from alembic.config import Config
    from alembic import command

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")