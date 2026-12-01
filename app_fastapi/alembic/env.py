from logging.config import fileConfig
import os
import sys

from alembic import context
from sqlalchemy import engine_from_config
from sqlalchemy import pool

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.database import Base  # noqa: E402
import app.models  # noqa: F401,E402

target_metadata = Base.metadata
APP_TABLES = {
    "radusers", "sitesettings", "device_groups", "naspermission",
    "callingstationid", "nas",
}


def include_object(obj, name, type_, reflected, compare_to):
    if type_ == "table":
        return name in APP_TABLES
    table = getattr(obj, "table", None)
    if table is not None and table.name not in APP_TABLES:
        return False
    return True


def database_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL must be set for Alembic")
    return url


def run_migrations_offline():
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = database_url().replace("%", "%%")
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()