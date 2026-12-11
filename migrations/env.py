from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401 - register mapped tables on Base.metadata
from app.database import Base, engine


if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

options = {"target_metadata": Base.metadata, "compare_type": True}
if context.is_offline_mode():
    context.configure(url=engine.url, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
